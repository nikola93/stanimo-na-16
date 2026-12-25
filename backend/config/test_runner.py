from django.test.runner import DiscoverRunner
from django.test.utils import override_settings

# Keys and addresses from backend/.env or .docker.env must not change what the tests see, so they run the same
# everywhere, also on GitHub. A test that needs one sets it itself, with override_settings.
WITHOUT_LOCAL_SETTINGS = {
    "RESEND_API_KEY": "",
    "ASSISTANT_KEY": "",
    "ASSISTANT_FIRE_URL": "",
    "ASSISTANT_FIRE_TOKEN": "",
    "MAIL_KEY": "",
    "SITE_URL": "/",
    # Hashed names need collectstatic first, see STORAGES in settings.py.
    "STORAGES": {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
}


class TestRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        self.local_settings = override_settings(**WITHOUT_LOCAL_SETTINGS)
        self.local_settings.enable()

    def teardown_test_environment(self, **kwargs):
        self.local_settings.disable()
        super().teardown_test_environment(**kwargs)
