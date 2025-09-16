# 뉴스 모아보기 (조선일보 · 한겨레 · 경향신문)

간단한 Flask 웹 앱으로 조선일보, 한겨레, 경향신문의 최신 뉴스와 인기 뉴스를 모아 보여줍니다.

## 실행 방법

1) (권장) 가상환경 생성 후 패키지 설치

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
```

2) 개발 서버 실행

```bash
python app.py
```

브라우저에서 `http://localhost:8000` 접속.

- 상단의 "새로고침" 버튼으로 수동 갱신
- 내부적으로 10분 TTL 캐시를 사용하여 과도한 요청을 방지합니다.

3) API/CLI

- API: `GET /api/news` 는 JSON 형태로 동일 데이터를 반환합니다.
- CLI로 한 번만 수집하여 출력하려면:

```bash
python cli_fetch.py
```

## 배포(퍼블리싱)

### 1) Docker로 배포

```bash
docker build -t nano-lab-news:latest .
docker run -d --name nano-news -p 8000:8000 nano-lab-news:latest
```

리버스 프록시(Nginx 등)에서 `http://127.0.0.1:8000`으로 프록시하면 HTTPS/도메인 설정이 가능합니다.

### 2) Gunicorn + Nginx (비-Docker)

```bash
python3 -m venv /opt/nano-news/venv
/opt/nano-news/venv/bin/pip install --upgrade pip
/opt/nano-news/venv/bin/pip install -r requirements.txt gunicorn

# 앱 실행 (테스트)
/opt/nano-news/venv/bin/gunicorn -w 3 -b 0.0.0.0:8000 app:app --timeout 60
```

Nginx 예시 설정(요약):

```
server {
  listen 80;
  server_name example.com;
  location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }
  location /static/ {
    alias /path/to/repo/static/;
  }
}
```

systemd 서비스 예시(선택):

```
[Unit]
Description=Nano News
After=network.target

[Service]
User=www-data
WorkingDirectory=/path/to/repo
Environment=PYTHONUNBUFFERED=1
ExecStart=/opt/nano-news/venv/bin/gunicorn -w 3 -b 127.0.0.1:8000 app:app --timeout 60
Restart=always

[Install]
WantedBy=multi-user.target
```

### 3) 환경 변수/네트워킹 유의사항

- 외부 뉴스 사이트에 접근해야 하므로, 서버의 아웃바운드 HTTP/HTTPS가 허용되어야 합니다.
- 포트는 기본 8000입니다. 필요 시 `-e PORT=XXXX` 또는 Nginx에서 포워딩하세요.
- 트래픽이 많은 경우 `gunicorn` 워커 수(`-w`)를 CPU 코어 수에 맞춰 늘리세요.

## GitHub 퍼블리싱

1) 새로운 GitHub 저장소를 만들고 로컬 코드를 푸시합니다.

```bash
git init
git add -A
git commit -m "feat: initial publish"
git branch -M main
git remote add origin https://github.com/<YOUR_ORG_OR_USER>/<YOUR_REPO>.git
git push -u origin main
```

2) GitHub Actions

- `.github/workflows/ci.yml`가 기본 검사(파이썬 컴파일 체크)를 실행합니다.
- `.github/workflows/docker-publish.yml`이 Docker 이미지를 GHCR로 퍼블리시합니다.
  - 첫 푸시 후, 저장소의 Settings → Actions → General에서 Workflow permissions에 "Read and write permissions"가 설정되어 있는지 확인하세요.
  - 이미지 경로: `ghcr.io/<owner>/<repo>:<tag>`

3) GHCR 이미지로 서비스 실행(옵션)

```bash
docker run -d -p 8000:8000 ghcr.io/<owner>/<repo>:latest
```

## GitHub Pages 자동 배포

`standalone/index.html`을 기반으로 정적 사이트를 생성해 GitHub Pages로 자동 배포합니다.

- 워크플로: `.github/workflows/pages.yml`
- 트리거: main/master 푸시, 수동 실행(workflow_dispatch), 매시간(schedule)
- 동작:
  1) 의존성 설치 후 `python cli_fetch.py > public/news.json`으로 최신 데이터 생성
  2) `static/` 과 `standalone/index.html`을 `public/`로 복사(경로 보정)
  3) GitHub Pages에 `public/` 디렉토리를 배포

설정 방법
1) 저장소 Settings → Pages에서 Build and deployment를 "GitHub Actions"로 선택
2) 푸시 또는 Actions에서 Pages 워크플로 수동 실행 → 배포 URL이 발급됩니다.
   - URL 예: `https://<owner>.github.io/<repo>/`

참고
- Pages는 정적 사이트이므로 서버가 필요하지 않습니다.
- 배포 주기를 바꾸려면 `.github/workflows/pages.yml` 의 `schedule.cron` 값을 수정하세요.
- 조직 정책에 따라 Actions 권한이 필요할 수 있습니다(저장소 Settings → Actions 권한 확인).


## 수집 방식 (요약)

- 최신: 각 매체의 RSS(가능한 경우)를 우선 시도 → 실패 시 메인 페이지에서 대표 헤드라인을 휴리스틱으로 추출
- 인기: 메인 페이지에서 "많이 본/인기/랭킹" 등 텍스트가 포함된 섹션을 찾아 링크를 수집

구조가 바뀌면 인기 섹션이 비거나 결과가 적을 수 있습니다. 이 경우 `news/sources.py` 의 설정을 조정하거나, `news/parse.py` 의 선택자/키워드를 보강하세요.

## 파일 개요

- `app.py` — Flask 서버 및 라우트(`/`, `/api/news`)
- `news/fetch.py` — HTTP GET + 10분 TTL 캐시
- `news/parse.py` — RSS 파싱(feedparser), HTML 파싱(BeautifulSoup) 유틸
- `news/sources.py` — 매체 정의(기본 URL, RSS 후보, 인기 섹션 키워드) 및 수집 로직
- `templates/index.html` — UI 템플릿
- `static/styles.css` — 간단한 스타일
- `cli_fetch.py` — 콘솔에서 즉시 수집해 JSON 출력

## 주의/한계

- 네트워크 접근 권한이 필요합니다. 서버가 외부 요청을 할 수 있도록 방화벽/프록시 설정을 확인하세요.
- 각 언론사 사이트 구조가 변경될 수 있습니다. 인기 섹션은 휴리스틱 탐색이므로 100% 안정적이지 않습니다.
- 요청을 최소화하기 위해 캐시 TTL(기본 10분)을 사용합니다. `news/fetch.py` 에서 조정 가능합니다.

## 커스터마이징 팁

- RSS가 확실하다면 `news/sources.py` 의 `rss_candidates` 에 정확한 RSS URL을 추가하세요.
- 인기 섹션의 제목 텍스트가 다르면 `popular_headings`(예: ["많이 본", "인기", "랭킹"])에 키워드를 보강하세요.
- 더 정밀한 인기 수집이 필요하면, 해당 매체 전용 파서를 추가하는 방식을 권장합니다.

```python
# 예시: 정확한 인기 페이지를 안다면 그 페이지에서 추출하도록 변경
# news/sources.py 내부에 전용 함수 추가 후 popular에서 호출
```

## 라이선스/이슈

- 이 코드는 학습/개인용으로 제공되며, 각 언론사 서비스 약관을 준수하세요.
- 문제가 있거나 고도화가 필요하면 이슈로 알려주세요.
