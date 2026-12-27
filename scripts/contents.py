"""The printed Contents, in order, with chapter and part opening pages."""

CONTENTS = [
    (1, "Part I: Historical", 1),
    (2, "Chapter I. Introduction", 3),
    (2, "Chapter II. Psychic Phenomena in Antiquity", 12),
    (2, "Chapter III. Modern Spiritualism", 23),
    (2, "Chapter IV. The Societies for Psychical Research", 32),
    (1, "Part II: Preliminary Problems", 41),
    (2, "Chapter V. The Problem of a Future Life", 43),
    (2, "Chapter VI. The Problems of Evidence", 54),
    (2, "Chapter VII. Human Personality", 67),
    (2, "Chapter VIII. Telepathy", 72),
    (2, "Chapter IX. Instances of Telepathy and Similar Phenomena", 82),
    (2, "Chapter X. The Process of Communicating", 104),
    (1, "Part III: Evidence of Survival", 123),
    (2, "Chapter XI. Experiences of Well-Known Persons", 125),
    (2, "Chapter XII. Spontaneous Incidents", 140),
    (2, "Chapter XIII. Experimental Incidents", 165),
    (2, "Chapter XIV. Robert Swain Gifford", 203),
    (2, "Chapter XV. Professor James", 231),
    (2, "Chapter XVI. Mark Twain", 249),
    (2, "Chapter XVII. Dr. Isaac K. Funk", 282),
    (2, "Chapter XVIII. Carroll D. Wright", 310),
    (2, "Chapter XIX. Explanations and Objections", 326),
    (1, "Part IV: Miscellaneous Questions", 333),
    (2, "Chapter XX. The Physical Phenomena of Spiritualism", 335),
    (2, "Chapter XXI. Mode of Life After Death", 352),
    (2, "Chapter XXII. Revelations of the Other World", 366),
    (2, "Chapter XXIII. Reincarnation", 377),
    (2, "Chapter XXIV. Obsession", 385),
    (2, "Chapter XXV. Mediumship", 401),
    (2, "Chapter XXVI. The Subconscious", 411),
    (2, "Chapter XXVII. Spiritualism, Religion and Science", 420),
    (2, "Chapter XXVIII. Psychology, Religion and Medicine", 428),
    (2, "Chapter XXIX. Psychic Research and the War", 443),
    (2, "Chapter XXX. Psychics and Politics", 454),
    (2, "Chapter XXXI. Summary and Reflections", 477),
]


def scan_leaf(page):
    return page + (16 if page <= 96 else 24 if page <= 208 else 32)
