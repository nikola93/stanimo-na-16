"""Replies of the inspections: receiving them, finding their petition, and answering them.

A Cloudflare Email Worker sends every email for the address of the site here, see deploy/mail-worker.js.
Anyone can write to that address, so nothing in an email is trusted.
"""

import json
import logging
import re
import secrets
from email import policy
from email.parser import BytesParser
from email.utils import make_msgid, parseaddr
from html.parser import HTMLParser
from urllib.request import Request, urlopen

import dkim
from dkim.dnsplug import get_txt
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import BigIntegerField, Case, Count, Exists, F, OuterRef, Q, Subquery, When
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ParseError
from rest_framework.parsers import BaseParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Message, MessageAttachment, Petition

logger = logging.getLogger(__name__)

# Cloudflare accepts emails up to 25 MB. The same limit is in deploy/nginx.conf.
MAX_MAIL_MB = 26
MAX_TEXT = 100_000
MAX_ATTACHMENTS = 20
# More signatures than this are not checked. One or two are usual.
MAX_SIGNATURES = 5


class HasMailKey(BasePermission):
    def has_permission(self, request, view):
        key = request.headers.get("Authorization", "").removeprefix("Bearer ")
        return bool(settings.MAIL_KEY) and secrets.compare_digest(key.encode(), settings.MAIL_KEY.encode())


class MailParser(BaseParser):
    media_type = "message/rfc822"

    def parse(self, stream, media_type=None, parser_context=None):
        limit = MAX_MAIL_MB * 1024 * 1024
        raw = stream.read(limit + 1)
        if not raw or len(raw) > limit:
            raise ParseError("The email is empty or too large.")
        return raw


class MailView(APIView):
    """Saves a raw email. The same email again changes nothing, so the worker can repeat a request."""

    permission_classes = [HasMailKey]
    parser_classes = [MailParser]

    def post(self, request):
        message = receive(request.data)
        return Response({"id": message.pk})


def clean(text, length):
    # PostgreSQL cannot store the null character.
    return text[:length].replace("\0", "").encode(errors="replace").decode()


def header(email, name):
    """A header as text in one line. Broken ones in spam can make the parser fail."""
    try:
        return " ".join(str(email.get(name, "")).split())
    except Exception:
        return ""


class HtmlText(HTMLParser):
    """The text of an HTML email. Its own layout is never shown, because it can hide or fake things."""

    HIDDEN = {"head", "style", "script"}
    LINES = {"br", "p", "div", "tr", "li", "h1", "h2", "h3"}

    def __init__(self, html):
        super().__init__()
        self.hidden = 0
        self.parts = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        # "</head>" can be left out.
        self.hidden = 0 if tag == "body" else self.hidden + (tag in self.HIDDEN)
        if tag in self.LINES:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        self.hidden = max(0, self.hidden - (tag in self.HIDDEN))

    def handle_data(self, data):
        if not self.hidden:
            # Line breaks in HTML are only spaces.
            self.parts.append(re.sub(r"\s+", " ", data))


def content(part):
    try:
        text = part.get_content()
    except (LookupError, UnicodeError):  # An unknown or wrong character set.
        text = (part.get_payload(decode=True) or b"").decode(errors="replace")
    if part.get_content_type() == "text/html":
        text = "".join(HtmlText(text[: 5 * MAX_TEXT]).parts)
    lines = []
    for line in text[: 2 * MAX_TEXT].splitlines():
        line = line.strip("\r\xa0 \t")
        # At most one empty line in a row.
        if line or (lines and lines[-1]):
            lines.append(line)
    return "\n".join(lines).strip()


def leaves(part):
    if part.get_content_maintype() == "multipart" and part.is_multipart():
        for child in part.iter_parts():
            yield from leaves(child)
    else:
        yield part


def attachments(email, body):
    for part in leaves(email):
        is_email = part.get_content_type() == "message/rfc822"
        if part is body or not (is_email or part.get_filename() or part.get_content_disposition() == "attachment"):
            continue
        data = part.get_payload(0).as_bytes() if is_email else part.get_payload(decode=True)
        name = part.get_filename() or ("poruka.eml" if is_email else "prilog")
        # Only the name, without folders.
        yield re.split(r"[\\/]", name)[-1], data or b""


def find_petition(subject, text, address):
    """The petition that an email answers, by its number in the subject, the numbers of reports, or the sender."""
    sent = Petition.objects.filter(sent_at__isnull=False)
    if number := re.search(r"\(predstavka (\d{1,9})\)", subject, re.IGNORECASE):
        if petition := sent.filter(pk=int(number[1])).first():
            return petition
    # Offices also write the number in Cyrillic, or with spaces.
    numbers = re.findall(r"\b(?:prijava|пријава)\s?[-–]\s?(\d{1,9})\b", f"{subject}\n{text}", re.IGNORECASE)
    for found in (
        sent.filter(reports__pk__in=[int(number) for number in numbers]),
        sent.filter(sent_to__contains=[address]),
    ):
        petitions = list(found.distinct()[:2])
        # With more than one, a person decides.
        if len(petitions) == 1:
            return petitions[0]
    return None


REPLY_PREFIX = re.compile(r"^\s*((re|aw|fw|fwd|odg|odgovor|одг|одговор)\s*:\s*)+", re.IGNORECASE)


# A subject that is found inside a longer one must not be a word or two, such as "Zahtev".
MIN_SUBJECT = 15


def bare_subject(subject):
    return " ".join(REPLY_PREFIX.sub("", subject).split()).casefold()


def find_request(email, subject, address):
    """Our sent message without a petition that an email answers: by the headers of the email, or by its subject."""
    sent = Message.objects.filter(incoming=False, sent_at__isnull=False, petition=None, letter_of=None)
    ids = f"{header(email, 'In-Reply-To')} {header(email, 'References')}".split()
    if ids and (earlier := sent.filter(message_id__in=ids).order_by("-sent_at").first()):
        if earlier.request:
            return earlier.request
        if earlier.is_request:
            return earlier
    # Many offices answer from another address and without these headers, but keep the subject, sometimes with a
    # word or a number of their own added to it.
    bare = bare_subject(subject)
    if not bare:
        return None
    requests = [(request, bare_subject(request.subject)) for request in sent.filter(answers=None, request=None)]
    same = [request for request, ours in requests if ours == bare]
    within = [request for request, ours in requests if len(ours) >= MIN_SUBJECT and ours in bare]
    for found in (same, within):
        # Requests with the same subject that went to several offices: the one that went to the sender.
        if len(found) > 1:
            found = [request for request in found if request.address == address]
        # With more than one, a person decides.
        if len(found) == 1:
            return found[0]
        if found:
            return None
    return None


def find_key(name, timeout=5):
    """The public key of a DKIM signature, from DNS. Tests replace it."""
    return get_txt(name, timeout=timeout)


def is_same_domain(signer, domain):
    """Whether one of them is the other or under it: beograd.gov.rs signs for inspekcija.beograd.gov.rs."""
    return signer == domain or domain.endswith(f".{signer}") or signer.endswith(f".{domain}")


def signs_everything(checker):
    """Whether the signature that was just checked covers the From line and the whole text (RFC 6376, 6.1.1 and 8.2).

    Without From in it, the line that names the sender could be another one. With l=, it covers only the beginning
    of the text, and anyone could add more after it.
    """
    return b"from" in checker.include_headers and b"l" not in checker.signature_fields


def signed_by_sender(raw, address):
    """Whether the domain of the sender signed the email (DKIM), so that nobody else could have written it.

    The From line alone proves nothing: anyone can write an address of an inspection there. A signature checks the
    whole email with a key that only the domain publishes. Many offices do not sign, so a person can still confirm.
    """
    domain = address.rpartition("@")[2].lower()
    if not domain:
        return False
    try:
        checker = dkim.DKIM(raw, timeout=5)
    except Exception:  # Not even the headers can be read.
        return False
    names = [name.lower() for name, _ in checker.headers]
    # With two From lines, the signature can be for another one than the one that is read.
    if names.count(b"from") != 1:
        return False
    count = names.count(b"dkim-signature")
    for index in range(min(count, MAX_SIGNATURES)):
        try:
            # Another server on the way, such as a mailing list, can also sign, so its domain must be the sender's.
            if (
                checker.verify(idx=index, dnsfunc=find_key)
                and signs_everything(checker)
                and is_same_domain(checker.domain.decode().lower(), domain)
            ):
                return True
        except Exception:  # A broken signature, or DNS does not answer. Then a person decides.
            logger.info("A DKIM signature could not be checked", exc_info=True)
    return False


def receive(raw):
    email = BytesParser(policy=policy.default).parsebytes(raw)
    message_id = clean(header(email, "Message-ID"), 995)
    if message_id and (known := Message.objects.filter(message_id=message_id).first()):
        return known

    name, address = parseaddr(header(email, "From"))
    subject = clean(header(email, "Subject"), 700)
    body = email.get_body(("plain", "html"))
    text = clean(content(body), MAX_TEXT) if body else ""
    address = clean(address.lower(), 254)
    petition = find_petition(subject, text, address)
    with transaction.atomic():
        message = Message.objects.create(
            incoming=True,
            petition=petition,
            request=None if petition else find_request(email, subject, address),
            address=address,
            name=clean(name, 200),
            subject=subject,
            text=text,
            message_id=message_id,
            sender_checked=signed_by_sender(raw, address),
        )
        for _, (file_name, data) in zip(range(MAX_ATTACHMENTS), attachments(email, body)):
            MessageAttachment.objects.create(
                message=message, name=clean(file_name, 200), file=ContentFile(data, name="attachment")
            )
    return message


def make_answer(message, text="", automatic=False):
    """A draft of an answer to a received email."""
    subject = message.subject if re.match(r"(?i)re:", message.subject) else f"Re: {message.subject}"
    return Message.objects.create(
        incoming=False,
        petition=message.petition,
        answers=message,
        request=message.request,
        address=message.address,
        name=message.name,
        subject=subject[:700],
        text=text,
        automatic=automatic,
    )


def make_message(petition):
    """A draft that answers no email, for example when the inspection is silent."""
    # The number finds the petition when somebody answers, also if a person has deleted it from the subject.
    number = f" (predstavka {petition.pk})"
    subject = f"Re: {petition.subject.replace(number, '')}"[: 700 - len(number)] + number
    return Message.objects.create(incoming=False, petition=petition, address=petition.sent_to[0], subject=subject)


def can_request_answer():
    return settings.DEBUG or bool(settings.ASSISTANT_FIRE_URL and settings.ASSISTANT_FIRE_TOKEN)


def request_answer(message):
    """Starts the daily job at once, to draft an answer to this email. Raises an OSError if it does not start.

    The job finds the email by answer_requested in its API, so nothing from the email is sent here.
    https://platform.claude.com/docs/en/api/claude-code/routines-fire
    """
    with transaction.atomic():
        # Locked, so that a double click does not start two jobs.
        message = Message.objects.select_for_update().get(pk=message.pk)
        if message.is_answer_awaited:
            return
        message.answer_requested_at = timezone.now()
        message.save()
    if settings.DEBUG:
        # The job works with the live site, so it could not see this email.
        return
    request = Request(
        settings.ASSISTANT_FIRE_URL,
        data=json.dumps({"text": f"Draft an answer to email {message.pk}."}).encode(),
        headers={
            "Authorization": f"Bearer {settings.ASSISTANT_FIRE_TOKEN}",
            "Content-Type": "application/json",
            "anthropic-version": "2026-10-21",
        },
    )
    try:
        urlopen(request, timeout=20).close()
    except OSError:
        Message.objects.filter(pk=message.pk).update(answer_requested_at=None)
        raise


def send_answer(message, user):
    """Sends a draft and records it. Raises an error if it is not accepted."""
    # See send_petition().
    headers = {"Resend-Idempotency-Key": f"message-{message.pk}-{message.created_at:%Y%m%d%H%M%S}"}
    # Our own id, so that an answer that names it in In-Reply-To finds this message, see find_request().
    message.message_id = make_msgid(domain=parseaddr(settings.PETITION_SENDER)[1].rpartition("@")[2] or None)
    headers["Message-ID"] = message.message_id
    if message.answers and message.answers.message_id:
        # Puts both emails into one conversation.
        headers |= {"In-Reply-To": message.answers.message_id, "References": message.answers.message_id}
    EmailMessage(
        subject=message.subject,
        # So that whoever the email is forwarded to can see what it answers.
        body="\n\n".join(filter(None, [message.text, message.quotation])),
        from_email=settings.PETITION_SENDER,
        to=[message.address],
        headers=headers,
    ).send()
    message.sent_at = timezone.now()
    message.sent_by = user
    message.save()


MESSAGE_TIME = Coalesce("sent_at", "created_at")
# One number for all emails about the same petition. Petitions are negative, so that they are never equal to an email.
# An email without a petition is a conversation of its own, with its answers, and so is a request of ours with
# the replies to it.
CONVERSATION = Case(
    When(petition__isnull=False, then=F("petition_id") * -1),
    When(letter_of__isnull=False, then=F("letter_of_id") * -1),
    When(request__isnull=False, then=F("request_id")),
    default=Coalesce("answers_id", "pk"),
    output_field=BigIntegerField(),
)
IS_DRAFT = Q(incoming=False, sent_at=None)


def same_conversations(messages):
    """All messages from the conversations of these ones."""
    found = messages.annotate(found=CONVERSATION).order_by().values("found")
    return Message.objects.annotate(conversation=CONVERSATION).filter(conversation__in=found)


def conversations():
    """The last message of every conversation, and what the list in the admin says about all of it."""
    messages = Message.objects.annotate(conversation=CONVERSATION)
    same = messages.filter(conversation=OuterRef("conversation")).order_by()
    # A draft is the last one only when there is nothing else.
    last = same.order_by(Case(When(IS_DRAFT, then=1), default=0), MESSAGE_TIME.desc(), "-pk")
    drafts = same.filter(IS_DRAFT).order_by("-created_at")
    count = same.exclude(IS_DRAFT).values("conversation").annotate(count=Count("pk")).values("count")
    return messages.filter(pk=Subquery(last.values("pk")[:1])).annotate(
        draft_id=Subquery(drafts.values("pk")[:1]),
        draft_automatic=Subquery(drafts.values("automatic")[:1]),
        message_count=Coalesce(Subquery(count), 0),
        is_unopened=Exists(same.filter(incoming=True, opened_at=None)),
    )


def conversation(petition=None, message=None):
    """The petition and all its emails, the oldest first. The current one is open, or else the last one."""
    if petition:
        emails = petition.messages.all()
    else:
        first = message.request or message.answers or message
        emails = Message.objects.filter(Q(pk=first.pk) | Q(answers=first) | Q(request=first))
    emails = emails.select_related("petition").prefetch_related("attachments", "drafts")
    emails = sorted(emails, key=lambda email: email.sent_at or email.created_at)
    finished = [email for email in emails if email.incoming or email.sent_at]
    # What a draft answers is open above it.
    opened = message and (message if message in finished else message.answers)
    if not opened and finished:
        opened = finished[-1]
    # Under a received email are the buttons for an answer to it. When one of ours is open, they are at the end of
    # the conversation, for the last email from the same address, or else the last one from anybody.
    received = [email for email in finished if email.incoming and email.address]
    same_address = [email for email in received if opened and email.address == opened.address]
    is_ours_open = not (opened and opened.incoming)
    return {
        "answer_to": next(reversed(same_address or received), None) if is_ours_open else None,
        "petition": petition,
        "petition_open": not opened,
        "emails": finished,
        "opened": opened,
        "drafts": [email for email in emails if email not in finished and email != message],
    }
