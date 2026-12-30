# 숏츠·릴스 자동 제작

발행한 글을 AI 음성이 들어간 세로 영상으로 만들고, Buffer에 유튜브 숏츠 **초안**으로 넣어요. 인스타 릴스는 운영자가 영상과 커버를 받아 직접 올려요. 이 폴더는 사이트에 게시되지 않아요.

## 흐름

1. 발행한 글로 대본 `scripts/YYYY-MM-DD-슬러그.json`을 쓰고, 같은 이름의 음성을 `voices/`에 만들어 `영상:` PR을 열어요.
2. PR이 열리면 GitHub Actions가 영상을 만들어 Buffer에 초안으로 넣어요. Merge는 대본을 보관하는 것이고, 게시와는 상관없어요.
3. 운영자가 올리라고 한 영상만 `publish/`에 대본과 같은 이름의 파일을 넣어요. `2026-12-30T19:00:00+09:00`처럼 시각을 적으면 예약되고, 없으면 바로 공개돼요. `초안`이라고 적으면 예약이 풀려요. Buffer 무료 플랜은 유튜브에 24시간에 1편까지만 올릴 수 있어서, 전날보다 5분 늦게 예약해요. 버리려면 초안을 지우고 PR을 Close해요.

같은 제목의 초안이나 게시물이 있으면 다시 넣지 않아요. 영상을 고쳐서 다시 넣으려면 Buffer에서 옛 초안을 먼저 지우고 Actions를 다시 실행해요.

## 처음 한 번

1. [Buffer](https://buffer.com)에 가입하고 유튜브 채널을 연결한다.
2. [Buffer API 설정](https://publish.buffer.com/settings/api)에서 `account:read`, `posts:read`, `posts:write`, `assets:read`, `assets:write` 권한으로 키를 만든다.
3. 저장소 Settings → Secrets and variables → Actions에 `BUFFER_API_KEY`라는 이름으로 넣는다. 키를 파일이나 대화에 적지 않는다.

키가 없으면 영상만 만들고 초안은 넣지 않아요.

## 대본 규칙

- 글에 있는 숫자만 써요. 글에 없는 숫자가 있으면 제작이 멈춰요.
- 첫 장면은 답이나 가장 놀라운 숫자로 시작해요. 전체는 30~55초로 맞춰요.
- 편마다 질문과 장면 순서를 다르게 해요. 앞의 세 편과 같은 장면 순서는 쓰지 않아요.
- `say`는 한 문장씩 나눠요. 화면 글자를 그대로 읽지 말고 이유나 뜻을 말해요.
- `WRITING_GUIDE.md`의 '하지 않는 것'을 영상에도 똑같이 지켜요. 기준 시점과 공식 기관 확인 안내를 넣어요.
- AI 음성을 썼다는 안내는 게시글에 자동으로 붙어요. 지우지 않아요.

화면은 1080x1920이고, 제목·숫자·자막·캐릭터는 모두 세로 420~1500px 안에 있어요. 인스타 웹이 가운데 1:1만 보여 줘도 잘리지 않아요. 밖으로 나가면 제작이 멈춰요.

`cover`는 인스타 커버 글자예요. `title`과 `value`는 꼭 넣고 `after`와 `note`는 필요할 때만 넣어요. 영상과 같은 이름의 PNG가 `out/`에 만들어지고, 글자는 가로 135~945px, 세로 420~1500px 안에 들어가요.

장면 종류(`type`): `number` 큰 숫자, `text` 문장, `bars` 가로 막대, `columns` 세로 막대, `steps` 항목 설명, `versus` 두 값 비교, `checks` O/X 목록, `months` 달력, `formula` 계산식, `end` 마무리. 필드는 `scripts/`의 예시를 따라요.

음성은 `voice.wav`의 목소리를 본떠서 매번 같은 사람처럼 들려요. 이 목소리는 AI로 디자인한 것이고 실제 사람의 목소리가 아니에요. 음성 모델은 [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS)예요.

배경음악은 `music.py`가 글마다 직접 만들어요. 남의 음원을 쓰지 않아요.

## 내 컴퓨터에서 만들기

```
cd _shorts
pip install -r requirements-voice.txt && npm ci && playwright install chromium
python voice.py scripts/2026-12-28-car-tax-annual-prepayment-discount.json   # 대본의 say를 고쳤을 때만. 10분쯤 걸려요
python make.py scripts/2026-12-28-car-tax-annual-prepayment-discount.json
```

`voice.py`는 읽은 소리를 다시 받아써서 숫자가 대본과 같은지 확인하고, 다르면 다시 읽어요. `확인 필요`가 나온 문장은 표현을 바꿔서 다시 돌려요.
