"""Explicit core alphabets, kept separate from text actually used in a product."""

import string
import unicodedata as ud
from dataclasses import dataclass


def characters(text):
    return {c for c in text if ud.category(c) not in {"Cc", "Cf", "Cs", "Zl", "Zp"}}


@dataclass(frozen=True)
class Language:
    title: str
    alphabet: str
    sample: str


LATIN = string.ascii_uppercase
CYR = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"


def lang(title, sample, extra="", alphabet=LATIN):
    upper = alphabet + extra
    return Language(title, "".join(dict.fromkeys(upper + upper.lower())), sample)


LANGS = {
    "en": lang("Английский", "The quick brown fox jumps over the lazy dog."),
    "ru": lang("Русский", "Съешь ещё этих мягких французских булок.", alphabet=CYR),
    "tr": Language(
        "Турецкий",
        "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZabcçdefgğhıijklmnoöprsştuüvyz",
        "İstanbul ışıkları, gökyüzü ve çiçekler.",
    ),
    "es": lang("Испанский", "¡Qué día tan bonito! ¿Dónde está el niño?", "ÁÉÍÑÓÚÜ¿¡"),
    "fr": lang("Французский", "À Noël, le cœur de la ville s’éveille.", "ÀÂÆÇÉÈÊËÎÏÔŒÙÛÜŸ"),
    "de": lang("Немецкий", "Über den Dächern grüßt der Frühling.", "ÄÖÜßẞ"),
    "pt": lang("Португальский", "Amanhã há música e pão de açúcar.", "ÁÀÂÃÇÉÊÍÓÔÕÚÜ"),
    "it": lang("Итальянский", "Città di luce, perché è già notte?", "ÀÈÉÌÍÎÒÓÙÚ"),
    "uk": lang(
        "Украинский", "Їжак і ґава зустрілися на узліссі.", alphabet="АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯ"
    ),
    "pl": lang("Польский", "Zażółć gęślą jaźń.", "ĄĆĘŁŃÓŚŹŻ"),
    "cs": lang("Чешский", "Příliš žluťoučký kůň úpěl ďábelské ódy.", "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"),
    "id": lang("Индонезийский", "Langit cerah di atas pulau."),
    "nl": lang("Нидерландский", "De zon schijnt boven de zee.", "ÁÉÍÓÚÀÈËÏÖÜ"),
    "ro": lang("Румынский", "În oraș se aud pași și cântece.", "ĂÂÎȘȚ"),
    "sv": lang("Шведский", "Små gröna öar i en blå sjö.", "ÅÄÖ"),
    "vi": lang(
        "Вьетнамский",
        "Tiếng Việt rất đẹp và giàu âm sắc.",
        "ĂÂĐÊÔƠƯÁÀẢÃẠẮẰẲẴẶẤẦẨẪẬÉÈẺẼẸẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌỐỒỔỖỘỚỜỞỠỢÚÙỦŨỤỨỪỬỮỰÝỲỶỸỴ",
    ),
    "el": lang(
        "Греческий", "Το φως του ήλιου στη θάλασσα.", alphabet="ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩΆΈΉΊΌΎΏΪΫςΐΰ"
    ),
}
DEFAULT = ["en", "ru", "tr", "es", "de", "fr", "pt"]


def required(codes, samples):
    return characters(
        "".join(LANGS[code].alphabet for code in codes) + "".join(text for _, text in samples)
    )


def label(char):
    return f"U+{ord(char):04X}"
