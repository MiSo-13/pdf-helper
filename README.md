# PDF Helper

PDF, Word 문서와 이미지를 하나의 PDF로 합치고 편집하는 데스크톱 프로그램입니다. 파일은 PC에서 처리하며 서버에 업로드하지 않습니다.

Free, offline PDF merger, splitter and editor for Windows, macOS, Linux and ChromeOS (Crostini).

[다운로드](https://github.com/MiSo-13/pdf-helper/releases) · [설치 및 실행](docs/install.md) · [사용 방법](docs/user-guide.md) · [변경 이력](CHANGELOG.md)

> 사용 안내는 v2.0.1 기준입니다. 최신 공개 버전은 [다운로드 페이지](https://github.com/MiSo-13/pdf-helper/releases/latest)에서 확인하세요.

## 주요 기능

- PDF, DOC, DOCX, PNG, JPG, JPEG 혼합 병합
- PDF 및 이미지 미리보기
- PDF 페이지 선택, 제외, 순서 변경, 회전
- PDF 분할, 용량 최적화, 북마크 및 페이지 번호 추가
- 암호화된 PDF 읽기 및 결과 PDF 비밀번호 설정 (AES-256)

## 설치

[Releases](https://github.com/MiSo-13/pdf-helper/releases)에서 운영체제에 맞는 파일을 받으세요.

| 운영체제 | 다운로드 파일 |
| --- | --- |
| Windows x64 | `PDF-Helper-windows-x64.exe` |
| macOS (Intel) | `PDF-Helper-macos-intel.zip` |
| macOS (Apple Silicon) | `PDF-Helper-macos-arm64.zip` |
| Linux x64 (ChromeOS 포함) | `pdf-helper_2.0.1_amd64.deb` 또는 `PDF-Helper-linux-x64` |
| Linux ARM64 | `pdf-helper_2.0.1_arm64.deb` 또는 `PDF-Helper-linux-arm64` |

ChromeOS에서는 Linux 개발 환경(Crostini)을 활성화하고 `.deb` 파일로 설치하면 앱 목록에서 실행할 수 있습니다. ARM64는 glibc 2.39 이상이 필요합니다. [ChromeOS 및 Linux 실행 안내](docs/install.md#linux--chromeos)

실행 파일을 사용할 때 Python 설치는 필요하지 않습니다. Word를 변환할 때만 [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/)가 필요합니다.

## 사용 방법

1. **파일 추가**로 병합할 파일을 선택합니다.
2. 목록을 드래그하거나 ▲/▼ 버튼으로 순서를 정합니다.
3. 필요하면 PDF를 더블클릭해 포함할 페이지를 편집합니다.
4. 저장 위치를 선택하고 비밀번호 및 부가 기능을 설정합니다.
5. **PDF 저장**을 누릅니다.

원본 파일은 수정하지 않습니다. 입력 PDF에 열람 비밀번호가 설정되어 있다면 기존 비밀번호가 필요합니다.

자세한 사용법과 오류 해결 방법은 [사용자 가이드](docs/user-guide.md)를 참고하세요.

## 라이선스

[GNU GPL v3.0](LICENSE) · 무료 사용 및 GPL 조건에 따른 수정·재배포 가능

## 개발 및 배포

[개발 안내](docs/architecture.md) · [릴리즈 절차](docs/release.md) · [라이선스](docs/licensing.md)

## 문의

오류나 개선 요청은 [Issues](https://github.com/MiSo-13/pdf-helper/issues)에 남겨 주세요.
