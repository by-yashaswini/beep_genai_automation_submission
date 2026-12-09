import re

_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U0001F1E6-\U0001F1FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200d]"
)
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
# Romanised-Hindi tokens that are not ordinary English words (deliberately conservative).
_HINGLISH = {
    "hai", "hain", "nahi", "nahin", "nhi", "mera", "meri", "mere", "mujhe", "mujhko", "kya", "kab",
    "kaise", "kyun", "kyu", "paisa", "paise", "pese", "aap", "aapka", "aapke", "apna", "apni", "karo",
    "kro", "kiya", "kijiye", "kijiye", "diya", "dijiye", "hua", "hui", "raha", "rahi", "rha", "abhi",
    "bhi", "chahiye", "chahie", "batao", "bataiye", "milega", "mila", "mili", "aaya", "aya", "gaya",
    "gayi", "gaye", "kat", "kata", "hoga", "hogi", "mai", "mein", "lekin", "aur", "ya", "tha", "thi",
    "ka", "ki", "ke", "ko", "se", "wala", "wali", "band", "bhejo", "bhej", "ho", "hum", "humne",
    "mujhe", "kitna", "kitne", "kitni", "sab", "kuch", "koi", "nhi", "kab", "tak", "pe", "par", "liya",
    "lena", "dena", "de", "do", "dena", "karna", "karni", "samajh", "dhanyavaad", "shukriya", "ji",
}


def words(text: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u097F']+", text.lower())


def count_words(text: str) -> int:
    return len(text.split())


def has_emoji(text: str) -> bool:
    return bool(_EMOJI.search(text))


def hinglish_hits(text: str) -> int:
    return sum(1 for w in words(text) if w in _HINGLISH)


def is_hinglish(text: str) -> bool:
    """Heuristic only; used for reporting, reply selection diversity and soft warnings."""
    if _DEVANAGARI.search(text):
        return True
    hits = hinglish_hits(text)
    return hits >= 2 or (hits >= 1 and len(words(text)) <= 4)
