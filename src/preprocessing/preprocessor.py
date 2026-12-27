import re
from typing import List, Set
import nltk
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer
import snowballstemmer

from src.core.interfaces import BasePreprocessor

class TextPreprocessor(BasePreprocessor):
    """
    RegEx tabanlı tokenization, Türkçe/İngilizce stop-word temizliği
    ve Porter/Snowball stemming işlemlerini yürüten ön işleme hattı.
    """

    SUPPORTED_LANGUAGES = {"en", "tr"}
    SUPPORTED_STEMMERS = {"snowball", "porter"}
    TURKISH_EXTRA_STOPWORDS: Set[str] = { "bir" }

    def __init__(
        self,
        language: str = "en",
        stemmer_type: str = "snowball",
        remove_stopwords: bool = True,
        min_token_length: int = 2,
    ) -> None:
        """
        :param language: 'en' (İngilizce) veya 'tr' (Türkçe)
        :param stemmer_type: 'snowball' (TR/EN) veya 'porter' (yalnızca EN)
        :param remove_stopwords: Stop-word temizliği aktif edilsin mi?
        :param min_token_length: Bu uzunluktan kısa token'lar elenir.
        """
        lang = language.lower()
        stemmer = stemmer_type.lower()

        if lang not in self.SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Desteklenmeyen dil: '{language}'. Seçenekler: {self.SUPPORTED_LANGUAGES}"
            )
        if stemmer not in self.SUPPORTED_STEMMERS:
            raise ValueError(
                f"Desteklenmeyen stemmer: '{stemmer}'. Seçenekler: {self.SUPPORTED_STEMMERS}"
            )
        if lang == "tr" and stemmer == "porter":
            raise ValueError("Porter stemmer yalnızca İngilizce dilini destekler; Türkçe için 'snowball' kullanın.")

        self.language = lang
        self.stemmer_type = stemmer
        self.remove_stopwords = remove_stopwords
        self.min_token_length = min_token_length

        # Sadece Latin ve Türkçe harflerden oluşan kelimeleri yakalayan derlenmiş RegEx
        self._token_pattern = re.compile(r"[a-zçğıöşü]+")
        self._stopwords: Set[str] = self._load_stopwords() if remove_stopwords else set()
        self._stemmer = self._init_stemmer()

    def _load_stopwords(self) -> Set[str]:
        """NLTK stop-word listesini yükler; yerelde yoksa indirir."""
        nltk_lang = "english" if self.language == "en" else "turkish"
        try:
            words = stopwords.words(nltk_lang)
        except LookupError:
            nltk.download("stopwords", quiet=True)
            words = stopwords.words(nltk_lang)

        # Stop-word'leri de aynı case-folding kuralından geçirip 0(1) arama için set yapıyoruz
        # NLTK'de bulunmayan Türkçe stop-word için ekleme yapıyoruz
        loaded = {self._case_fold(w) for w in words}
        if self.language == "tr":
            loaded.update(self.TURKISH_EXTRA_STOPWORDS)
        return loaded

    def _init_stemmer(self):
        """Dil ve algoritma seçimine göre uygun stemmer nesnesini döndürür."""
        if self.language == "en" and self.stemmer_type == "porter":
            return PorterStemmer()
        snowball_lang = "english" if self.language == "en" else "turkish"
        return snowballstemmer.stemmer(snowball_lang)

    def _case_fold(self, text: str) -> str:
        """Türkçe İ/I uyumlu küçük harf dönüşümü."""
        if self.language == "tr":
            text = text.replace("İ", "i").replace("I", "ı")
        return text.lower()

    def _stem_word(self, token: str) -> str:
        """Tek bir kelimeyi seçili stemmer ile köküne indirger."""
        if isinstance(self._stemmer, PorterStemmer):
            return self._stemmer.stem(token)
        return self._stemmer.stemWord(token)

    def tokenize(self, text: str) -> List[str]:
        """
        Metni küçük harfe çevirir ve RegEx ile ham token listesine böler.
        (Noktalama işaretleri ve sayılar burada elenir.)
        """
        if not text:
            return []
        normalized = self._case_fold(text)
        return self._token_pattern.findall(normalized)

    def process(self, text: str) -> List[str]:
        """
        Tam ön işleme hattı:
        Tokenize -> Uzunluk filtresi -> Stop-word temizliği -> Stemming
        """
        tokens = self.tokenize(text)
        processed_tokens: List[str] = []

        for token in tokens:
            if len(token) < self.min_token_length:
                continue
            if self.remove_stopwords and token in self._stopwords:
                continue

            stem = self._stem_word(token)
            if len(stem) >= self.min_token_length:
                processed_tokens.append(stem)

        return processed_tokens