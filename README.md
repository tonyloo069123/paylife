# 월급·생활비 계산소

GitHub Pages(Jekyll)로 돌아가는 정적 사이트예요. 별도 서버·빌드 도구가 필요 없어요.

## 구성
- `pay/` 월급 계산기(주휴수당, 퇴직금)
- `living/` 생활비 계산기(자동차 유지비, 구독·고정비)
- `_posts/` 글 (매일 초안이 PR로 올라와요)
- `_shorts/` 글을 유튜브 숏츠·인스타 릴스 영상으로 만들어 올리는 도구 (사이트에는 안 보여요)
- `WRITING_GUIDE.md` 초안 작성 규칙, `TOPICS.md` 주제 대기열 (사이트에는 안 보여요)

## 처음 한 번
1. 저장소 Settings → Pages → Source를 `Deploy from a branch`, Branch를 `main` / `(root)`로 저장
2. `_config.yml`의 `url`과 `baseurl`이 저장소 주소와 맞는지 확인
3. 도메인을 연결하면 `baseurl`을 `""`로 바꾸고 Settings → Pages → Custom domain에 입력

## 매일 운영
- 아침에 `초안:` PR이 올라오면 GitHub 앱에서 읽고 **Merge**(발행) 또는 **Close**(버림)
- 숫자가 의심되면 PR 본문의 '확인 필요' 링크를 눌러 확인
