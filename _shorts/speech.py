"""자막 문장을 음성 모델이 읽을 한글로 바꾼다. 예: 18,280원 -> 만 팔천이백팔십 원"""
import re

DIGITS = "영일이삼사오육칠팔구"
PHONE = "공일이삼사오육칠팔구"
NATIVE = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉", "열", "열한", "열두"]
NATIVE_UNITS = "시간|개|명|번|가지|달|대|장|살|시"
UNITS = {"cc": "씨씨", "km": "킬로미터", "kWh": "킬로와트시", "GB": "기가", "%": "퍼센트"}
WORDS = {"STAX": "스택스", "K-패스": "케이패스", "DB형": "디비형", "DC형": "디씨형", "TV": "티브이", "AI": "에이아이"}


def sino(n):
    if n == 0:
        return "영"
    parts, big = [], ["", "만", "억", "조"]
    for power in range(4):
        n, chunk = divmod(n, 10000)
        if not chunk:
            continue
        text = ""
        for place, name in ((1000, "천"), (100, "백"), (10, "십"), (1, "")):
            digit = chunk // place % 10
            if digit:
                text += ("" if digit == 1 and name else DIGITS[digit]) + name
        if power == 1 and chunk == 1:
            text = ""
        parts.insert(0, text + big[power])
    # "만 칠백"은 이어 읽으면 "천칠백"처럼 들려서 사이를 띄운다
    return re.sub(r"만 (?=[이삼사오육칠팔구]?(?:[백십]|천$))", "만, ", " ".join(parts))


def number(text):
    whole, _, fraction = text.replace(",", "").partition(".")
    spoken = sino(int(whole))
    return spoken + (" 점 " + "".join(DIGITS[int(d)] for d in fraction) if fraction else "")


def to_speech(text):
    for word, spoken in WORDS.items():
        text = text.replace(word, spoken)
    # 상담 전화번호는 한 자리씩 읽는다
    text = re.sub(r"(?<![\d,.])(1350|1372|114)(?![\d,.]*\d|원|만)", lambda m: "".join(PHONE[int(d)] for d in m[1]), text)
    text = re.sub(r"\b6월", "유월", text)
    text = re.sub(r"\b10월", "시월", text)
    text = re.sub(r"\s*~\s*(?=\d)", "에서 ", text)
    text = re.sub(
        rf"(?<![\d.,])(\d{{1,2}})({NATIVE_UNITS})(?!급|당)",
        lambda m: f"{NATIVE[int(m[1])]} {m[2]}" if 1 <= int(m[1]) <= 12 else m[0],
        text,
    )
    pattern = r"(\d[\d,]*(?:\.\d+)?)(" + "|".join(UNITS) + r")?"

    def spell(m):
        after = m.string[m.end():m.end() + 1]
        unit = UNITS.get(m[2], "")
        return number(m[1]) + (" " + unit if unit else " " if "가" <= after <= "힣" and after not in "월로만" else "")

    text = re.sub(pattern, spell, text)
    # "매달 만 사천 원"은 "매달만 사천 원"처럼 들려서 만 앞에서 쉰다
    return re.sub(r"(?<=[가-힣]) 만,? (?=[일이삼사오육칠팔구]?[천백십])", ", 만 ", text)
