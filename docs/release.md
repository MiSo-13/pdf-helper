# 릴리즈 절차

이 문서는 유지보수용입니다. 실행 파일 다운로드와 설치 방법은 [설치 및 실행](install.md)을 참고하세요.

## 로컬 빌드

Python 3.12 환경에서:

```bash
python -m pip install -c constraints-ci.txt -r requirements-dev.txt "pyinstaller>=6,<7"
python scripts/build_with_icon.py
python scripts/collect_release_licenses.py dist/THIRD-PARTY-LICENSES.zip
```

빌드 스크립트는 공통 앱 아이콘을 생성하고 현재 운영체제용 실행 파일 또는 앱 번들을 `dist/`에 만듭니다. Linux에서는 시스템에 `dpkg-deb`가 설치된 경우 `python scripts/build_deb.py`로 현재 아키텍처의 `.deb`도 만들 수 있습니다. `.deb`는 데스크톱 런처와 사용자별 저장 경로를 지원합니다. 배포용 빌드는 아래 CI의 glibc 기준을 사용합니다.

macOS Intel은 cryptography를 정적 OpenSSL 연결로 빌드합니다. 정확한 설정과 검사는 [빌드 워크플로](../.github/workflows/build-release.yml)를 따릅니다.

## 공개 전 검사

[다중 운영체제 빌드](https://github.com/MiSo-13/pdf-helper/actions/workflows/build-release.yml)를 PR 또는 Run workflow에서 실행합니다. 태그 없는 빌드는 Actions artifact만 생성합니다.

- [ ] 전체 회귀 테스트와 패키지 실행 검사 통과
- [ ] Windows x64, macOS Intel/ARM64, Linux x64/ARM64 빌드 통과
- [ ] Linux x64/ARM64 `.deb` 설치·실행·제거 검사 통과
- [ ] 실제 기기에서 실행, LibreOffice 변환/취소, 대용량 파일 확인
- [ ] ChromeOS에서 파일 선택/복사/저장 및 공유 폴더 확인
- [ ] [라이선스 및 소스 제공 조건](licensing.md) 확인
- [ ] `pdf_helper/__init__.py` 버전 및 [CHANGELOG](../CHANGELOG.md) 확인

패키지 실행 검사는 `--preview-smoke-test`와 `--gui-smoke-test`로 수행합니다. Linux의 GUI 검사는 Xvfb의 xcb 환경에서 실행합니다. Linux x64 빌드는 Ubuntu 22.04, ARM64 빌드는 Ubuntu 24.04 기준입니다. CI 통과만으로 실제 Crostini 호환성이 보장되지는 않습니다.

## 릴리즈 초안 생성

관리자만 `main`에 병합된 커밋을 기준으로 버전 태그를 생성합니다. 예:

```bash
git switch main
git pull --ff-only origin main
git tag -a v2.0.1 -m "PDF Helper v2.0.0"
git push origin v2.0.0
```

워크플로는 공식 저장소, main 병합 여부, 루트 `LICENSE`와 태그/앱 버전의 일치를 검사합니다. 다섯 플랫폼 빌드가 성공하면 실행 파일, Linux amd64/arm64 `.deb`, 플랫폼별 `THIRD-PARTY-LICENSES-*.zip`, `SHA256SUMS.txt`를 [Releases](https://github.com/MiSo-13/pdf-helper/releases)의 **초안**에 업로드합니다.

## 정식 공개

초안에서 실행 파일과 체크섬을 확인하고, [라이선스 안내](licensing.md)의 배포·대응 소스 제공 항목을 모두 충족한 뒤 관리자가 Publish release를 실행합니다. 릴리즈 설명에는 해당 버전의 변경 사항과 소스 다운로드 위치를 안내합니다. 자동 공개는 하지 않습니다.

기존 태그는 덮어쓰지 않습니다. Windows/macOS 코드 서명 및 공증은 아직 적용하지 않습니다.
