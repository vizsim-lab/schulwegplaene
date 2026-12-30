"""Namen einzelner Beschäftigter aus Funden heraushalten.

Webseiten nennen neben den Plänen Ansprechpersonen, manche schreiben sie sogar in die Dateinamen.
In Daten, Doku und Issues gehören sie nicht. `ohne` kürzt Texte, `nennt` prüft Links. Beides
arbeitet mit Mustern und einer Liste häufiger Vornamen, denn Schulen heißen selbst nach Menschen:
„Thomas Mann“ ist in „Thomas Mann Schule“ erlaubt. Ein seltener Vorname kann durchrutschen, darum
sind Textauszüge kurz, und Kontaktangaben gehen gar nicht mit.
"""

from __future__ import annotations

import re

VORNAMEN = """
Achim Ada Adelheid Adrian Agnes Ahmet Aileen Albert Albrecht Aleksandra Alena Alessandro Alex Alexa
Alexander Alexandra Alfons Alfred Ali Alice Alina Alma Alwin Amelie Amira Anastasia Andre André
Andrea Andreas Andrej Andrzej Anette Angela Angelika Anica Anika Anita Anja Anke Anna Anne Anneke
Annelie Anneliese Annemarie Annett Annette Annika Anselm Antje Anton Antonia Antonio Ariane Armin
Arne Arno Arnold Arthur Artur Aslı Astrid Axel Aylin Ayse Ayşe Barbara Bärbel Bastian Beate
Benedikt Benjamin Berit Bernadette Bernd Bernhard Berthold Bettina Bianca Birgit Birte Bjarne Björn
Bodo Boris Brigitte Britt Britta Burkhard Børge Camilla Carina Carl Carla Carlo Carlos Carmen
Carola Carolin Carolina Caroline Carsten Catharina Cathleen Cathrin Cedric Celine Cem Charlotte
Christa Christel Christian Christiane Christin Christina Christine Christoph Christopher Clara
Claudia Claus Clemens Conny Constantin Constanze Cordula Corinna Cornelia Cosima Cyrill Dagmar
Damian Dana Daniel Daniela Daria Dario Dariusz David Denis Denise Dennis Denny Desiree Detlef Diana
Diane Dieter Diethard Dietmar Dietrich Dilek Dimitri Dino Dirk Dominic Dominik Dominika Dominique
Doris Dorothea Dorothee Dörte Dragan Dunja Eberhard Eckard Eckhard Edda Edeltraud Edgar Edith
Eduard Edwin Egon Ekaterina Elena Elfi Elfriede Elias Elif Elisa Elisabeth Elke Ella Ellen Elmar
Elvira Emanuel Emanuele Emil Emilia Emma Emre Enrico Erhard Eric Erich Erik Erika Erna Ernst Erwin
Esra Esther Eugen Eva Evelin Evelyn Evi Ewa Ewald Fabian Fabienne Fabio Falk Fatih Fatma Felix
Ferdinand Finn Fiona Florian Frank Franz Franz-Josef Franziska Frauke Frederic Frederick Frederik
Frederike Friederike Friedhelm Friedrich Fritz Gabi Gabriele Gaby Georg Georgia Georgio Gerald
Geraldine Gerd Gerda Gerhard Gerlinde Gernot Gero Gert Gertrud Gesa Gesine Gianni Giorgio Giovanni
Gisela Giuseppe Gordon Gottfried Götz Gregor Greta Gudrun Guido Gunda Gundula Gunnar Gunter Günter
Günther Gustav Hakan Hanna Hannah Hanne Hannelore Hannes Hanno Hans Hans-Joachim Hans-Jürgen
Hans-Peter Harald Hartmut Hartwig Hasan Hatice Hedwig Heidemarie Heidi Heidrun Heike Heiko Heiner
Heinrich Heinz Heinz-Peter Helen Helena Helene Helga Helge Helmut Helmuth Hendrik Henning Henriette
Henrik Henry Herbert Hermann Hilde Hildegard Hilke Hinnerk Holger Horst Hubert Hüseyin Ibrahim Ilja
Ilka Ilona Ilse Imke Ina Ines Inga Inge Ingeborg Ingmar Ingo Ingrid Inka Irena Irene Irina Iris
Irmgard Isabel Isabell Isabella Isabelle Ivana Ivo Ivonne Jacob Jacqueline Jakob Jan Jana Janet
Janin Janina Janine Janna Janne Jannik Jannis Jaqueline Jaroslaw Jasmin Jasper Jeanette Jeannette
Jeannine Jelena Jennifer Jenny Jens Jens-Peter Jeremias Jessica Joachim Joana Joanna Jochen Joerg
Johann Johannes Jolanta Jonas Jonathan Jörg Jörn Josef Josefine Joshua Jost Judith Juergen Jule
Julia Julian Juliana Juliane Julie Jürgen Juri Jutta Kai Karen Karin Karina Karl Karl-Heinz
Karl-Josef Karla Karola Karolin Karoline Karsten Kaspar Katarina Katharina Kathleen Kathrin Kati
Katinka Katja Katrin Katy Kay Kemal Kerstin Kevin Kira Kirsten Klara Klaus Konrad Konstantin
Konstanze Kordula Korinna Kornelia Krista Kristian Kristiane Kristin Kristina Krzysztof Kurt Lara
Larissa Lars Laura Lea Leah Lena Leo Leon Leonard Leonhard Leonie Leopold Leyla Liane Lidia
Lieselotte Lilian Lilli Lilly Linda Linus Lisa Lisbeth Lore Lorenz Lothar Louis Louisa Louise Luca
Lucas Lucia Lucian Lucie Ludger Ludmila Ludwig Luis Luisa Luise Luka Lukas Lutz Lydia Madeleine
Madlen Magda Magdalena Maike Maja Malin Malte Mandy Manfred Manja Manon Manuel Manuela Mara Marc
Marc-Oliver Marcel Marcella Marcin Marco Marcus Mareike Marek Maren Margarete Margarita Margit
Margitta Margot Margret Maria Marianne Marie Mariella Marija Marika Marina Mario Marion Marita
Marius Markus Marlene Marlies Marlis Marta Marten Martin Martina Marvin Mathias Mathilde Mathis
Mats Matteo Matthias Maurice Mauro Max Maximilian Mechthild Mechtild Mehmet Meike Meinhard Meinolf
Melanie Melina Melissa Merle Merlin Merve Mia Micha Michael Michaela Mike Milan Milena Mina Mira
Mirco Miriam Mirja Mirjam Mirko Mona Monika Moritz Muhammed Murat Mustafa Myriam Nadia Nadin Nadine
Nadja Natalia Natalie Natascha Nathalie Nathan Nathanael Nathaniel Nele Nico Nicola Nicolai Nicolas
Nicole Nicolette Niels Niklas Niko Nikola Nikolai Nils Nina Noah Nora Norbert Nurcan Nurten Olaf
Ole Oleg Olga Oliver Omar Ömer Orhan Ortrud Oskar Osman Otmar Ottmar Otto Oxana Özgür Özlem Pamela
Paola Paolo Pascal Patricia Patrick Paul Paula Paulina Pauline Pawel Peer Peggy Peter Petr Petra
Philipp Pia Pierre Pietro Piotr Pius Raimund Rainer Ralf Ralph Ralph-Peter Ramona Raphael Raphaela
Rasmus Rebecca Rebekka Regina Regine Regula Reiner Reinhard Reinhild Reinhilde Reinhold Renate Rene
René Ricarda Ricardo Richard Rico Rita Ritva Robert Roberto Robin Roger Roland Rolf Roman Romy
Ronald Ronja Ronny Rosa Rosalinde Rosemarie Rosi Roswitha Roxana Ruben Rudi Rüdiger Rudolf Rupert
Ruth Sabine Sabrina Salvatore Samuel Sandra Sandro Sara Sarah Sascha Saskia Sebastian Selina Semra
Serkan Sevda Sibylle Siegbert Siegfried Sigrid Sigrun Sigurd Silke Silvana Silvia Simon Simona
Simone Sina Siri Sofia Sofie Sofonias Solveig Sonja Sönke Sophia Sophie Sören Stefan Stefania
Stefanie Stefano Steffen Steffi Stephan Stephanie Susan Susann Susanna Susanne Svea Sven Svenja
Swen Swetlana Sybille Sylke Sylvia Tabea Tamara Tania Tanja Tanya Tarek Tatjana Teresa Tessa Thea
Thekla Theo Theodor Theres Theresa Therese Thies Thilo Thomas Thorben Thore Thorge Thorsten Till
Tilman Tilo Tim Timo Timon Tina Tino Tobias Tom Tomasz Toni Torben Torsten Traudel Traugott Traute
Tristan Udo Ulf Uli Ulla Ulrich Ulrike Ümit Undine Urs Ursel Ursula Urte Uschi Uta Ute Uwe Valentin
Valentina Valerie Vanessa Veit Vera Verena Veronika Viktor Viktoria Vincent Vinzenz Viola Vitali
Vivian Viviane Vivien Vivienne Volker Volkmar Walburga Waldemar Walter Waltraud Wencke Wendelin
Wenke Werner Wiebke Wieland Wilfred Wilfried Wilhelm Willi Willy Wilma Winfried Wladimir
Wolf-Dieter Wolfgang Wolfhard Wolfram Xaver Xenia Yannick Yannik Yannis Yasemin Yusuf Yvette Yvonne
Zeljko Zeynep Zoe
""".split()
_VOR = "|".join(VORNAMEN)
_KEIN_NACHNAME = (r"(?:\w*[Ss]chul|Gymnasi|Stra(?:ß|ss)|Platz|Weg|Haus|Kirche|Kinder|Stadt|"
                  r"Gemeinde|Grund-|Haupt-|Real-|Mittel-|Berufs|(?:[GKO]?GS|IGS|GMS|RS|HS)\b)")
# Wortgrenzen auch dort, wo Seiten Wörter aneinanderkleben: „Rektorin Erika MusterHauptstraße“
_AB, _BIS = r"(?<![A-ZÄÖÜ])", r"(?![a-zäöüß])"
_NACH = rf"[A-ZÄÖÜ][a-zäöüß]{{2,}}(?:-(?!{_KEIN_NACHNAME})[A-ZÄÖÜ][a-zäöüß]+)?{_BIS}"
# ab hier folgt in Texten meist eine Person mit Telefon und Mail
KONTAKT = re.compile(r"Ansprechpartner|Ansprechperson|Mitarbeiterprofil|Kontakt|Telefon|Tel\.|"
                     r"E-?Mail|@|Sachbearbeit|Detailansicht|\bFrau\b|\bHerrn?\b|\bGr(?:u|ü)ße?n?\b|\bgez\.|"
                     r"\b0\d{2,5}\s?[/ -]\s?\d[\d /-]{3,}", re.I)
# „Muster, Erika“ und „Erika Muster“, aber nicht „Thomas Mann Schule“
KOMMA = re.compile(rf"{_AB}{_NACH},[ _+]{{0,2}}"
                   rf"(?:{_VOR}|August|Can|Hagen|Jordan|Kim|Wolf){_BIS}")
FREI = re.compile(rf"{_AB}(?:{_VOR}) (?!{_KEIN_NACHNAME}){_NACH}(?!-?\s?{_KEIN_NACHNAME})")
PUNKT = re.compile(rf"{_AB}(?:{_VOR})\.(?!{_KEIN_NACHNAME}){_NACH}")  # Anmeldename: „Erika.Muster“
# „M. Muster“, aber nicht „z. B. Planungsamt“ und nicht die Aufzählung „A. Wie …“
INITIAL = re.compile(rf"(?<![\w.-])(?<![zuZU]\. )(?:[A-ZÄÖÜ]\. ?){{1,2}}(?!{_KEIN_NACHNAME}|"
                     rf"(?:W(?:ie|as|o|er|ann|arum|elche)|D(?:er|ie|as)|Am|Im|In|Bei|Zum|Zur){_BIS})"
                     rf"{_NACH}(?!-?\s?{_KEIN_NACHNAME})")
# „Muster Erika“, so stehen Namen in Listen der Verwaltung
UMGEKEHRT = re.compile(rf"{_AB}(?:von )?(?!{_KEIN_NACHNAME}|(?:Sankt|König|Kaiser|Beiträge))"
                       rf"{_NACH} (?:{_VOR})(?=von |[^\w-]|$|[A-ZÄÖÜ])(?! [A-ZÄÖÜ])")
# Neben einem Amt ist auch ein seltener Name einer
_AMT = (r"(?:(?:[Kk]on|[Pp]ro|[Dd]i)?[Rr]ektor|Schulleiter|Hausmeister|Sekretär|Stellvertreter|"
        r"[Rr]eferent|Dezernent|Bürgermeister|Landrat|Verkehrsob(?:mann|frau)|Schulleitung|"
        r"Verkehrsbeauftragte|Sekretariat)(?:in|r)?")
AMT = re.compile(rf"(?P<amt>{_AMT}(?:: ?|,? ))(?!{_KEIN_NACHNAME}|(?:Kollegium|Sekretariat|"
                 rf"Schulleitung|Verwaltung|Öffnung|Sprech|Service)|\w+(?:straße|weg|platz)\b)"
                 rf"{_NACH}(?: [A-ZÄÖÜ][a-zäöüß]+{_BIS}){{0,2}}|"
                 rf"{_AB}{_NACH}(?=(?:, | ?[(–-] ?){_AMT})")
# Am Rand eines Auszugs fehlt der Vorname: „Muster von der Gemeinde Beispielstadt erklärt …“
RAND = re.compile(
    rf"^(?!{_KEIN_NACHNAME}|(?:D(?:er|ie|as|en|em|iese\w*)|Eine?\w?|Alle|Viele|Erstellt|Erarbeitet|"
    rf"Entwickelt|Herausgegeben|Auszug|Flyer|Hinweise|Infos?|Informationen|Karten?|Pläne|Tipps|"
    rf"Vertreter\w*){_BIS}){_NACH}(?=,? (?:von der|vom|aus der|aus dem) (?:\w+(?:en|er) )?"
    rf"(?:Stadt|Gemeinde|Markt|(?:Land)?[Kk]reis|Polizei|Verkehrs|Ordnungs|Bau|Straßen|Tiefbau|"
    rf"Landrats|Schul|Planungs|Ingenieur|Büro|Amt|Fach|Eltern|ADAC))")
SEITE = re.compile(r"in[-_ +]bearbe|"  # Arbeitsstand, im Namen der Datei oft auch, wer daran sitzt
                   r"staff\d|/mitarbeiter|/personen?/|ansprechpartner|benutzerordner|"
                   # Fotoportale schreiben den Namen in die Datei: „erika-muster-x7-unsplash.jpg“
                   r"unsplash|pexels|pixabay|shutterstock|adobe-?stock|istock|"
                   r"\bfoto[ _:]+[a-zäöüß]{3,}[ _][a-zäöüß]{3,}(?=[ _]|\.jpe?g)|"
                   r"[\w.-]+(?:@|%40)[\w-]+\.\w", re.I)
ORDNER = re.compile(rf"/(?:{_VOR})/")  # Ablage einer Person: „/Dateien/Erika/plan.pdf“
# In Adressen stehen Namen oft klein: „/aktuelles/erika-muster-hoert-auf.html“. Pläne sind
# ausgenommen, sie heißen wie ihre Schule: „/schulwegplaene/03_astrid_lindgren.pdf“
_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})
_KLEIN = "|".join(sorted({v.lower() for v in VORNAMEN}
                         | {v.lower().translate(_UMLAUTE) for v in VORNAMEN}))
_ORT = (r"(?:schul(?!w)|gymn|campus|kolleg|stra(?:ß|ss)e|platz|allee|haus|kirche|halle|park|kita|"
        r"kinderg|stift|(?:gs|str)\b)")
KLEIN = re.compile(rf"(?<![:/])/(?:[^/ ]*[_.+-])?(?:{_KLEIN})[_.+-](?![^/ ]{{0,40}}{_ORT})"
                   rf"[a-zäöüß]{{4,}}", re.I)
PLANWORT = re.compile(r"schul-?_?(?:rad-?_?)?wege?s?[-_ ]?(?:pl(?:a|ä|ae)n|karte|flyer)|"
                      r"schulwegsicherungspl|/schulwege?/|schulwege?\.(?:pdf|jpe?g|png)", re.I)
# Mit Anrede oder Amt ist es auch ohne Vornamen eine Person: „Rektorin_Frau_Muster.jpg“,
# „/frau-muster-geht.html“. Aber nicht „Bürgermeister-Muster-Schule“
_TITEL = r"(?:(?:Frau|Herrn?|Dr|Prof)[ _.+-]+)*"
_ALS_ORT = rf"(?![^/ ]{{0,40}}(?i:{_ORT}))"
ANREDE = re.compile(rf"(?:^|[/_.+-])(?:frau|herrn?|ob)[_.+-]+(?:(?:dr|prof)[_.+-]+)*{_ALS_ORT}"
                    r"(?!(?:und|oder|der|die|das|ein|eine|es|im|in|am|an|zu)[_.+-])[a-zäöüß]{3,}",
                    re.I)
AMT_IM_LINK = re.compile(r"(?:[Rr]ektor|Schulleiter|B(?:ü|ue)rgermeister|Landrat)(?:in)?[_.+-]+"
                         rf"{_TITEL}{_ALS_ORT}(?!Sprech|Wahl|Besuch|Kandidat|Brief)"
                         r"[A-ZÄÖÜ][a-zäöüß]{2,}")
# „Grundschule Theodor Heuss“, „Oberschule ‚Marie Curie‘“: So heißt die Schule. In Links darf ein
# Wort dazwischen stehen: „Grundschule Wiesa Sophie Scholl“, „Grundschule St. Johannes Balve“
_SCHULE = r"(?:schule|gymnasium|zentrum|kolleg|campus|\b(?:GS|GGS|KGS|IGS|GMS))"
SCHULE_DAVOR = re.compile(_SCHULE + r"[ „“\"‚]{1,3}$", re.I)
SCHULE_IM_LINK = re.compile(_SCHULE + r"(?: [\wäöüß.-]{2,15})?[ „“\"‚]{1,3}$", re.I)


def _person(m: re.Match, schule: re.Pattern = SCHULE_DAVOR) -> bool:
    return not schule.search(m.string[max(0, m.start() - 35):m.start()])


def nennt(text: str) -> bool:
    """Steht in einem Link (Adresse samt Text, dekodiert) der Name einer Person?"""
    mit_luecken = text.replace("_", " ")  # „/N._Muster/plan.pdf“
    return (any(m.search(text) for m in (KOMMA, SEITE, ORDNER, ANREDE, AMT_IM_LINK))
            or bool(KLEIN.search(text) and not PLANWORT.search(text))
            or any(_person(m, SCHULE_IM_LINK) for r, t in ((FREI, text), (INITIAL, mit_luecken))
                   for m in r.finditer(t)))


def ersetze(text: str) -> str:
    """Namen als „…“."""
    text = PUNKT.sub("…", RAND.sub("…", KOMMA.sub("…", text)))
    for r in (FREI, UMGEKEHRT, INITIAL):
        text = r.sub(lambda m: "…" if _person(m) else m[0], text)
    return AMT.sub(lambda m: f"{m['amt'] or ''}…", text)


def ohne(text: str) -> str:
    """Text bis zur ersten Kontaktangabe, Namen davor als „…“."""
    return ersetze(KONTAKT.split(text, maxsplit=1)[0])
