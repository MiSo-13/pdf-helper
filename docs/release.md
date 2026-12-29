# PDF Helper 배포 안내

PDF Helper는 Python 코드를 실행하지 않고 운영체제별 파일을 다운로드해 사용할 수 있습니다.

## 다운로드

[최신 버전 다운로드](https://github.com/MiSo-13/pdf-helper/releases/latest)

| 운영체제 | 받을 파일 | 실행 방법 |
| --- | --- | --- |
| Windows 10/11 x64 | `PDF-Helper-windows-x64.exe` | 파일을 다운로드해 더블클릭 |
| macOS Intel | `PDF-Helper-macos-intel.zip` | 압축 해제 후 `PDF-Helper.app` 실행 |
| macOS Apple Silicon (M 시리즈) | `PDF-Helper-macos-arm64.zip` | 압축 해제 후 `PDF-Helper.app` 실행 |
| Linux x64 (Intel/AMD) | `PDF-Helper-linux-x64` | 실행 권한 부여 후 실행 |
| Linux ARM64 | `PDF-Helper-linux-arm64` | 실행 권한 부여 후 실행 |
| ChromeOS Linux 개발 환경(Crostini) | CPU에 맞는 Linux 파일 | Linux 파일 폴더에 넣고 실행 |

압축 파일과 실행 파일에는 Python 런타임과 필수 Python 패키지가 포함되어 있습니다. **별도의 Python이나 pip 설치는 필요하지 않습니다.** Word 문서 변환은 별도 LibreOffice가 필요하지만 PDF 파일끼리는 LibreOffice 없이 병합할 수 있습니다.

### Linux / ChromeOS

다운로드한 파일이 있는 폴더에서 실행 권한을 한 번 설정합니다.

```bash
chmod +x PDF-Helper-linux-x64
./PDF-Helper-linux-x64
```

ARM64 기기에서는 파일명을 `PDF-Helper-linux-arm64`로 바꾸세요.

일부 Linux 배포판에서는 Qt의 시스템 라이브러리가 추가로 필요할 수 있습니다. ChromeOS에서는 설정 → 개발자 → Linux 개발 환경을 먼저 활성화하세요.

### Windows / macOS 보안 경고

현재 배포 파일에는 상용 코드 서명·공증을 적용하지 않습니다. Windows SmartScreen 또는 macOS Gatekeeper가 출처 미확인 앱이라는 경고를 표시할 수 있습니다. GitHub 릴리즈와 출처가 일치하는지 확인한 경우에만 실행하세요.

macOS에서는 파일을 Finder에서 Control-클릭하여 열거나 시스템 설정 → 개인정보 보호 및 보안에서 앱 실행을 허용해야 할 수 있습니다.

### ChromeOS 파일 드래그 앤 드롭

Crostini의 X11(xcb) GUI에서는 ChromeOS 기본 파일 앱의 드래그 앤 드롭 이벤트가 전달되지 않을 수 있습니다. 파일을 복사(Ctrl+C)한 뒤 PDF Helper의 파일 목록에서 Ctrl+V를 사용하거나 **파일 추가** 메뉴를 이용하세요.

설정은 실행 파일 옆 `data/config/settings.json`, 로그는 `logs/`에 저장되므로 쓰기 가능한 폴더에서 실행하는 것을 권장합니다.

## 관리자: 새 버전 릴리즈하는 방법

릴리즈는 **main에 변경 사항을 Merge한 후** 해당 커밋에 버전 태그를 생성해 진행합니다.

### 1. 준비

1. PR을 main에 Merge합니다.
2. GitHub Actions의 테스트가 통과했는지 확인합니다.
3. `main` 브랜치에서 코드 및 버전을 최종 확인합니다.

### 2. 태그 푸시

로컬 저장소에서:

```bash
git switch main
git pull --ff-only origin main
git tag -a v2.0.0 -m "PDF Helper v2.0.0"
git push origin v2.0.0
```

위 명령은 승인 후에만 실행합니다. 앱의 `pdf_helper.__version__`과 일치하는 새 태그를 사용하며 기존 태그를 덮어쓰지 마세요.

### 3. 자동 빌드 및 릴리즈 확인

태그 `v*`가 푸시되면 [다중 운영체제 빌드](https://github.com/MiSo-13/pdf-helper/actions/workflows/build-release.yml)가 자동 실행됩니다.

1. Windows x64, macOS Intel/Apple Silicon, Linux x64/ARM64를 각각 빌드합니다.
2. 운영체제별 실행 파일을 Actions artifact로 업로드합니다.
3. 모든 빌드가 성공하면 GitHub Release에 파일을 첨부합니다.

릴리즈 위치: https://github.com/MiSo-13/pdf-helper/releases

### 4. 태그 없이 사전 빌드 테스트

GitHub → Actions → **다중 운영체제 빌드** → **Run workflow** → 브랜치 선택 → 실행.

`workflow_dispatch`는 빌드 파일을 Actions Artifacts에만 업로드하며 GitHub Release를 생성하지 않습니다. 검증 결과를 확인한 뒤 태그 릴리즈를 진행하세요.

## 배포 주의 사항

- 현재 배포는 설치 프로그램(MSI/DMG/DEB)이 아닌 **바로 실행하는 독립 실행형 패키지**입니다.
- Windows/macOS의 서명 및 공증은 아직 적용되지 않았습니다.
- macOS와 Linux는 실제 기기에서 처음 실행 테스트를 권장합니다.
- 공개 Release가 생성되지 않았으면 `releases/latest`에서 다운로드할 파일이 보이지 않을 수 있습니다.

## 앱 아이콘

모든 빌드에서 외부 이미지 없이 생성한 PDF Helper 전용 아이콘을 사용합니다. Windows ICO, macOS ICNS, Linux/ChromeOS 창 PNG를 같은 원본 코드에서 생성합니다.

## PDFium 미리보기 패키징

PyInstaller 빌드에 pypdfium2 및 pypdfium2_raw의 네이티브 라이브러리와 패키지 메타데이터를 포함합니다. 각 OS에서 실행 파일의 `--preview-smoke-test` 옵션으로 실제 PDF 렌더링을 검사합니다. 릴리즈에는 플랫폼별 `THIRD-PARTY-LICENSES-<platform>.zip`을 함께 첨부하며, 이는 해당 환경에 설치된 wheel의 라이선스 파일입니다. 로컬 빌드 배포 시 `python scripts/collect_release_licenses.py dist/THIRD-PARTY-LICENSES.zip`으로 고지를 함께 생성하세요. ChromeOS는 기존 Crostini Linux x64/ARM64 방식이며 실제 장치의 glibc/Qt 호환성은 별도 확인이 필요합니다.

## Pillow 이미지 변환 패키징

PNG/JPEG/PDF Pillow 플러그인과 패키지 메타데이터를 PyInstaller에 포함합니다. 기존 `--preview-smoke-test`는 PNG/JPEG 미리보기, 이미지 혼합 PDF 생성 및 PDFium 렌더링까지 검사합니다. `THIRD-PARTY-LICENSES-<platform>.zip`에는 Pillow 및 주요 의존성의 고지와 버전 인벤토리를 함께 수집합니다. 전체 준수 확인은 별도입니다. 실제 ChromeOS 장치와 Windows/macOS의 배포 실행 검증은 별도로 필요합니다.

## 릴리즈 승인 체크리스트 (v2.0.0 후보)

- [ ] PR 및 main 단위/GUI 회귀 테스트 통과
- [ ] PR 또는 수동 다중 운영체제 빌드 5개 조합 모두 성공 (Windows x64, macOS Intel/ARM64, Linux x64/ARM64)
- [ ] 각 패키지 `--preview-smoke-test` (PDF/PNG/JPEG, AES-256 분할 및 번호)와 `--gui-smoke-test` 통과. Linux는 Xvfb xcb 검사 포함
- [ ] 실제 Chromebook에서 glibc/CPU 확인, Linux 파일 및 공유 폴더의 선택/클립보드/저장/분할/한글 경로 검증. 공유 파일시스템의 안전한 분할 이동 미지원 시 Linux 파일 영역 사용
- [ ] 실제 LibreOffice 변환/취소, Windows/macOS UI 동작, 대용량 메모리 및 로그 확인
- [ ] PyQt6/Qt 및 기타 의존성의 라이선스와 프로젝트 배포 조건 검토, 필요한 소스/고지 제공 방식 결정. 수집 ZIP과 manifest는 검토 자료이며 전체 법적 검토를 대체하지 않는다.
- [ ] 최종 버전/변경 이력 확인 후 승인된 v* 태그 생성

PR 빌드는 결과물을 Actions artifact로만 업로드하고 GitHub Release를 만들지 않습니다. 릴리즈 생성은 태그 push에만 실행됩니다. CI/빌드는 `constraints-ci.txt`를 공통 적용하되 PyInstaller는 6.x 범위를 사용하므로 완전한 재현 빌드는 아닙니다. Linux x64는 Ubuntu 22.04, ARM64는 Ubuntu 24.04 기반으로 검증하며 이보다 오래된 glibc 및 실제 Crostini는 별도로 확인해야 합니다.

Linux 패키징에서는 Qt xcb 플러그인이 사용하는 `libxcb-shape0`, `libxcb-keysyms1`, `libxcb-icccm4`를 포함한 시스템 의존성을 빌드 전에 설치하고 Xvfb에서 GUI 실행을 검사합니다.

### macOS Intel 암호화 패키징

macOS Intel 빌드는 `constraints-ci.txt`의 cryptography 버전을 유지하면서 Homebrew OpenSSL을 정적으로 연결해 소스에서 빌드합니다. `otool -L`로 cryptography 네이티브 모듈의 OpenSSL 동적 의존성이 없는지 확인하고, 동일한 암호화 및 GUI 패키지 실행 검사를 수행합니다. 로컬 Intel macOS에서 직접 빌드할 때도 동일한 방식을 적용하세요.

```bash
brew install openssl@3 rust
OPENSSL_DIR="$(brew --prefix openssl@3)" OPENSSL_STATIC=1 \
  python -m pip install --no-cache-dir --force-reinstall --no-binary cryptography -c constraints-ci.txt cryptography
```

정적으로 포함한 OpenSSL을 비롯한 암호화 의존성의 배포 라이선스 고지도 릴리즈 전 검토 대상에 포함합니다.

## v2.0.0 공개 전 확인

[변경 이력](../CHANGELOG.md) · [배포 라이선스 검토](licensing.md)

정식 태그 발행 전에 프로젝트 라이선스 승인과 실제 기기 검증이 필요합니다. 워크플로는 LICENSE의 존재와 태그/앱 버전 일치를 검사하며, 성공하면 배포 파일 및 플랫폼별 고지 ZIP의 SHA-256 체크섬을 `SHA256SUMS.txt`에 기록합니다. 예: Linux에서는 다운로드한 파일과 체크섬 목록을 같은 폴더에 두고 `sha256sum --ignore-missing -c SHA256SUMS.txt`를 실행하세요. 체크섬은 파일 무결성 검사이며 코드 서명을 대신하지 않습니다.
