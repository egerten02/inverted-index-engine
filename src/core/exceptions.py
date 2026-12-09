class IndexEngineError(Exception):
    """Proje genelindeki tüm hatalar için temel sınıf."""


class CorpusLoadError(IndexEngineError):
    """Veri seti okuma veya format hatası."""


class CompressionError(IndexEngineError):
    """Gap/VB encode-decode bütünlük hatası."""


class QuerySyntaxError(IndexEngineError):
    """Geçersiz Boole operatörü veya dengesiz parantez hatası."""