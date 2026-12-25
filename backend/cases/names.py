"""Common Serbian first names, for removing personal names from public texts. See correspondence.py."""

FIRST_NAMES_LATIN = """
Aleksa Aleksandar Aleksandra Ana Anđela Anđelka Andrea Andrej Andrija Anica Ankica Biljana Blagoje Bojan Bojana
Borislav Borislava Boris Branislav Branislava Branka Branko Brankica Budimir Ceca Cvetko Cvijeta Danica Danijel Danijela
Danilo Darko Dejan Desanka Dijana Dimitrije Dobrila Dragan Dragana Dragica Dragiša Drago Dragoljub Dragomir Dragoslav
Dražen Dubravka Dušan Dušica Duško Đorđe Đurđa Đuro Emilija Filip Gordana Goran Gorica Gvozden Hristina Igor Ilija Irena
Ivan Ivana Ivica Jadranka Jagoda Jakov Jasmina Jasna Jelena Jelica Jovan Jovana Jovanka Jasmin Kristina Katarina Konstantin
Kosta Lazar Lela Lidija Ljiljana Ljubica Ljubiša Ljubomir Ljubinka Luka Maja Marija Marina Marinko Marko Mateja Matija
Mila Milan Milana Milanka Mile Milena Milenko Mileta Milica Milija Milivoje Miljan Miljana Milka Milo Miloš Milorad
Milosav Milovan Milutin Mira Mirjana Mirko Miroslav Miroslava Mirela Mladen Momčilo Momir Nada Nadežda Natalija Nataša
Nebojša Nedeljko Nemanja Nenad Nevena Nikola Nikolina Nina Novak Obrad Olga Olivera Ognjen Pavle Petar Predrag Radan
Radenko Radica Radiša Radmila Radojica Radomir Radosav Radoslav Radovan Ranko Ratko Rade Ružica Sanja Sara Saša Simo Simona Siniša
Slađana Slavica Slaviša Slavko Slobodan Slobodanka Smiljana Snežana Sofija Sonja Srđan Srećko Stana Stanislav Stanka
Stefan Stevan Stojan Strahinja Svetlana Svetozar Tamara Tanja Tatjana Teodora Tihomir Tijana Tomislav Uroš Valentina
Vanja Vasilije Veljko Vera Verica Vesna Veselin Vladan Vladana Vladimir Vladislav Vlado Vojislav Vojin Vuk Vukašin
Zdravko Zlata Zlatko Zoran Zorana Zorica Zvonko Željko Željka Žarko Živko Živana Života Zora Jelisaveta Božidar Božana
Bogdan Bogdana Velimir Vidoje Mihajlo Mihailo Milutinka Ana-Marija Petra Helena Neda Dunja Lana Iva Lena Una Ksenija
Aca Aco Adnan Aida Alen Almir Amela Amir Antonije Armin Arsenije Atila Bane Boško Časlav Čedomir Dalibor Daliborka
Damir Daniel Dario David Davor Denis Dino Dobrica Dobrivoje Edin Edina Elvir Emina Emir Enes Erika Ervin Eržebet Ferenc
Gojko Goranka Gradimir Haris Ilona Ištvan Janoš Jovica Jugoslav Kenan Krsto Laslo Lejla Marijana Marta Martin Mihael
Miodrag Mirsad Mirza Mitar Muamer Nikica Novica Oliver Rajko Rasim Rastko Ratomir Relja Robert Samir Sava Sead Selma
Senad Sreten Srboljub Stanko Stanoje Staniša Suzana Šaban Šandor Tadija Tarik Tibor Trifun Velibor Viktor Viktorija
Violeta Vitomir Vlastimir Vojkan Vukan Zdenko Zoltan Zvezdan Živan Živojin Živorad
"""


def _cyrillic(word):
    pairs = [
        ("Lj", "Љ"), ("lj", "љ"), ("Nj", "Њ"), ("nj", "њ"), ("Dž", "Џ"), ("dž", "џ"),
    ]
    letters = dict(
        zip(
            "ABVGDĐEŽZIJKLMNOPRSTĆUFHCČŠabvgdđežzijklmnoprstćufhcčš",
            "АБВГДЂЕЖЗИЈКЛМНОПРСТЋУФХЦЧШабвгдђежзијклмнопрстћуфхцчш",
        )
    )
    for latin, cyrillic in pairs:
        word = word.replace(latin, cyrillic)
    return "".join(letters.get(letter, letter) for letter in word)


FIRST_NAMES = {name for name in FIRST_NAMES_LATIN.split() if name.isalpha() or "-" in name}
FIRST_NAMES |= {_cyrillic(name) for name in FIRST_NAMES}


def _forms(name):
    """The name in all cases: Ana, Ane, Ani, Anu, Anom; Marko, Marka, Marku; Milan, Milana, Milanu."""
    if name[-1] in "aoeао":
        stem = name[:-1]
        return {name, *(stem + ending for ending in ("a", "e", "i", "u", "om", "oj", "а", "е", "и", "у", "ом", "ој"))}
    return {name, *(name + ending for ending in ("a", "e", "u", "om", "ом", "а", "е", "у"))}


NAME_FORMS = {form for name in FIRST_NAMES for form in _forms(name)}

# Words before a name that make it part of a street, a school or another place, which stay: Ulica Nikole Pašića.
PLACE_WORDS = {
    *"ulica ul bulevar trg naselje vojvode kneza kneginje kralja kraljice cara carice generala patrijarha".split(),
    *"despota svetog svete sv oš oš. škola škole gimnazija gimnazije most dom doma bolnica bolnice".split(),
    *"улица ул булевар трг насеље војводе кнеза кнегиње краља краљице цара генерала патријарха".split(),
    *"деспота светог свете ош школа школе гимназија гимназије мост дом дома болница болнице".split(),
}


def _both(words):
    return {*words, *(_cyrillic(word) for word in words)}


# Words of address and short titles. The capitalized word after them is a name, also when it is alone: gospodine Kovač.
HONORIFICS = _both(
    {
        *"g gdin gđa gđica dr mr prof doc dipl inž ing arh građ".split(),
        *(stem + ending for stem in ("gospodin", "gospođ", "gospođic") for ending in ("", "a", "e", "i", "o", "u", "om")),
    }
)

# What a person is or does. Two capitalized words after such a word are a name: inženjer Edin Drljo.
# One word is not enough, because it is often an institution: direktor Infrastrukture.
TITLES = _both(
    {
        stem + ending
        for stem in (
            "inženjer inženjerk arhitekt profesor profesork doktor doktork docent inspektor inspektork direktor "
            "direktork direktoric načelnik načelnic sekretar sekretark poslanik poslanic ministar ministr ministark "
            "advokat advokatic sudij tužilac tužioc tužiteljk šef šefic rukovodilac rukovodioc predsednik predsednic "
            "gradonačelnik gradonačelnic zamenik zamenic pomoćnik pomoćnic odbornik odbornic savetnik savetnic "
            "referent veštak geometar geometr koleg koleginic novinar novinark portparol projektant izvođač "
            "upravnik upravnic vlasnik vlasnic"
        ).split()
        for ending in ("", "a", "e", "i", "o", "u", "om")
    }
)
