import unittest

from speech import to_speech


class SpeechTest(unittest.TestCase):
    def test_reads_numbers_in_korean(self):
        for text, spoken in {
            "18,280원": "만 팔천이백팔십 원",
            "171,200원": "십칠만 천이백 원",
            "10,700원": "만, 칠백 원",
            "매달 14,750원": "매달, 만 사천칠백오십 원",
            "30,580원": "삼만, 오백팔십 원",
            "100,000원": "십만 원",
            "3,600만 원": "삼천육백만 원",
            "약 4.58%": "약 사 점 오팔 퍼센트",
            "1,998cc": "천구백구십팔 씨씨",
            "1월 16일~31일": "일월 십육 일에서 삼십일 일",
            "6월과 12월": "유월과 십이월",
            "주 15시간": "주 십오 시간",
            "3시간": "세 시간",
            "209로 나누면": "이백구로 나누면",
            "2027년": "이천이십칠 년",
            "1350": "일삼오공",
            "114에": "일일사에",
            "1350에": "일삼오공에",
            "1372 소비자상담센터": "일삼칠이 소비자상담센터",
        }.items():
            with self.subTest(text):
                self.assertEqual(to_speech(text), spoken)


if __name__ == "__main__":
    unittest.main()
