# 설치 및 실행

[다운로드 페이지](https://github.com/MiSo-13/pdf-helper/releases)에서 원하는 버전을 선택하고 Assets의 운영체제별 실행 파일을 받습니다. 아래 안내는 v2.0.1 기준이며 이전 버전의 기능과 요구사항은 다를 수 있습니다.

별도 Python 설치는 필요하지 않습니다. 단일 실행 파일은 로그와 설정을 저장할 수 있도록 쓰기 권한이 있는 위치에 두세요. `.deb` 설치형은 사용자 홈에 설정과 로그를 저장합니다.

## Windows

`PDF-Helper-windows-x64.exe`를 다운로드해 실행합니다.

## macOS

Intel Mac은 `PDF-Helper-macos-intel.zip`, M 시리즈 Mac은 `PDF-Helper-macos-arm64.zip`을 받습니다. 압축을 풀고 `PDF-Helper.app`을 실행합니다.

Windows와 macOS 배포 파일에는 코드 서명 및 공증이 적용되지 않아 보안 경고가 표시될 수 있습니다. 공식 저장소에서 받은 파일인지 확인하고, 운영체제에서 제공하는 앱별 실행 허용 절차를 이용하세요. 시스템 전체의 보안 설정을 끌 필요는 없습니다.

## Linux / ChromeOS

ChromeOS에서는 설정에서 Linux 개발 환경을 활성화하고, 다운로드한 파일을 **Linux 파일** 폴더로 옮깁니다.

터미널에서 CPU와 glibc 버전을 확인합니다.

```bash
uname -m
ldd --version
```

| CPU | 설치 패키지 / 단일 실행 파일 | 최소 glibc |
| --- | --- | --- |
| `x86_64` | `pdf-helper_2.0.1_amd64.deb` / `PDF-Helper-linux-x64` | 2.35 이상 |
| `aarch64` | `pdf-helper_2.0.1_arm64.deb` / `PDF-Helper-linux-arm64` | 2.39 이상 |

Debian 12 기반 ARM64 Crostini에서는 최신 ARM64 실행 파일이 동작하지 않을 수 있습니다. 실제 기기 및 배포판에 따라 추가 시스템 라이브러리가 필요할 수 있습니다.

### 설치 패키지 (`.deb`, 권장)

ChromeOS 파일 앱에서 다운로드한 `.deb` 파일을 더블클릭하여 Linux에 설치합니다. 또는 터미널에서 다운로드한 파일이 있는 폴더로 이동한 뒤 실행합니다.

```bash
sudo apt update
sudo apt install ./pdf-helper_2.0.1_amd64.deb
```

ARM64에서는 `pdf-helper_2.0.1_arm64.deb`를 사용하세요. 설치 후 ChromeOS 앱 목록의 **Linux 앱 → PDF Helper**에서 실행하거나 터미널에서 `pdf-helper`를 실행합니다.

업데이트는 새 버전의 `.deb`를 같은 방식으로 설치하면 됩니다. 삭제하려면 `sudo apt remove pdf-helper`를 실행합니다. 설정은 `~/.config/pdf-helper/settings.json`, 로그는 `~/.local/state/pdf-helper/logs/`에 저장되며, XDG 환경변수로 변경할 수 있습니다.

기존 단일 실행 파일 및 직접 만든 앱 아이콘은 자동으로 삭제되지 않습니다. 설정을 옮기려면 기존 실행 파일 옆의 `data/config/settings.json`을 설치형 앱의 설정 위치로 복사하세요(앱을 먼저 종료하고 기존 대상 파일이 있다면 백업).

### 단일 실행 파일

설치하지 않고 사용하려면 다운로드한 파일이 있는 폴더에서 실행합니다.

```bash
chmod +x PDF-Helper-linux-x64
./PDF-Helper-linux-x64
```

ARM64에서는 위 두 명령의 파일명을 `PDF-Helper-linux-arm64`로 변경하세요.

Qt 또는 xcb 관련 오류로 실행되지 않는다면 Debian/Ubuntu/Crostini에서 다음 패키지를 설치합니다.

```bash
sudo apt update
sudo apt install -y libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-shape0 libxcb-keysyms1 libxcb-icccm4
```

Crostini에서 파일 드래그가 안 되는 경우 파일 앱에서 복사한 뒤 프로그램 목록에 Ctrl+V로 붙여넣거나 **파일 추가** 메뉴를 사용하세요. 다운로드 폴더나 외부 드라이브의 파일은 Linux에 공유해야 접근할 수 있습니다.

## Word 문서 사용하기

DOC/DOCX를 추가하려면 LibreOffice가 필요합니다. PDF와 이미지만 사용하는 경우 설치하지 않아도 됩니다.

앱에서 설치 안내를 따르거나 [LibreOffice 공식 사이트](https://www.libreoffice.org/download/download-libreoffice/)에서 설치합니다.

| 환경 | 터미널 설치 방법 |
| --- | --- |
| Windows (winget) | `winget install --id TheDocumentFoundation.LibreOffice --exact` |
| macOS (Homebrew) | `brew install --cask libreoffice` |
| Debian/Ubuntu/ChromeOS | `sudo apt update && sudo apt install -y libreoffice-writer` |

설치 후 PDF Helper를 다시 실행하세요.

## 다운로드 파일 확인 (선택)

릴리즈에 `SHA256SUMS.txt`가 제공되는 경우 다운로드한 파일의 SHA-256 값과 비교할 수 있습니다. Linux에서는 파일과 체크섬 목록을 같은 폴더에 두고 다음 명령을 실행합니다.

```bash
sha256sum --ignore-missing -c SHA256SUMS.txt
```

[사용자 가이드](user-guide.md) · [README](../README.md)
