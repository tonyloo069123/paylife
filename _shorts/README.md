# 숏츠·릴스 자동 제작

발행한 글 하나를 AI 음성이 들어간 세로 영상으로 만들고, 유튜브 숏츠와 인스타 릴스에 올려요. 이 폴더는 사이트에 게시되지 않아요.

## 매일 흐름

1. 글이 발행되면 그 글로 대본 `scripts/YYYY-MM-DD-슬러그.json`을 쓰고 `영상:` PR을 열어요.
2. 영상을 보고 **Merge**(올리기) 또는 **Close**(버리기)를 눌러요.
3. Merge하면 GitHub Actions가 영상을 만들어 Buffer에 넘기고, 그날 저녁 6시(한국 시간)에 두 곳에 올라가요. 6시가 지났으면 바로 올라가요.

올라가기 전에는 Buffer에서 취소할 수 있어요. 실패하면 Actions → 숏츠·릴스 → Run workflow에 대본 경로를 넣어 다시 실행해요. 이미 예약된 채널은 건너뛰어요.

## 처음 한 번

1. 인스타 계정을 프로페셔널(비즈니스) 계정으로 바꾼다.
2. [Buffer](https://buffer.com)에 가입하고 유튜브와 인스타 채널을 연결한다.
3. [Buffer API 설정](https://publish.buffer.com/settings/api)에서 `account:read`, `posts:read`, `posts:write`, `assets:read`, `assets:write` 권한으로 키를 만든다.
4. 저장소 Settings → Secrets and variables → Actions에 `BUFFER_API_KEY`라는 이름으로 넣는다. 키를 파일이나 대화에 적지 않는다.

키가 없으면 영상만 만들고 올리지 않아요.

## 대본 규칙

- 글에 있는 숫자만 써요. 글에 없는 숫자가 있으면 제작이 멈춰요.
- 첫 장면은 답이나 가장 놀라운 숫자로 시작해요. 전체는 30~55초로 맞춰요.
- 편마다 질문과 장면 순서를 다르게 해요. 앞의 세 편과 같은 장면 순서는 쓰지 않아요.
- `say`는 한 문장씩 나눠요. 화면 글자를 그대로 읽지 말고 이유나 뜻을 말해요.
- `WRITING_GUIDE.md`의 '하지 않는 것'을 영상에도 똑같이 지켜요. 기준 시점과 공식 기관 확인 안내를 넣어요.
- AI 음성을 썼다는 안내는 게시글에 자동으로 붙어요. 음성 모델의 사용 조건이라 지우지 않아요.

장면 종류(`type`): `number` 큰 숫자, `text` 문장, `bars` 가로 막대, `columns` 세로 막대, `steps` 항목 설명, `versus` 두 값 비교, `checks` O/X 목록, `months` 달력, `formula` 계산식, `end` 마무리. 필드는 `scripts/`의 예시를 따라요.

음성(`voice`): 기본은 다정하고 차분한 여성 `F5`예요. 여성 `F1`~`F5`, 남성 `M1`~`M5` 중에서 고를 수 있어요. 음성 모델은 [Supertonic](https://github.com/supertone-inc/supertonic)이에요.

배경음악은 `music.py`가 글마다 직접 만들어요. 남의 음원을 쓰지 않아요.

## 내 컴퓨터에서 만들기

```
cd _shorts
pip install -r requirements.txt && npm ci && playwright install chromium
python make.py scripts/2026-12-28-car-tax-annual-prepayment-discount.json
```
