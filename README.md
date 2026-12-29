# PDF Helper

**[최신 버전 다운로드](https://github.com/MiSo-13/pdf-helper/releases/latest)** · [OS별 설치·실행 및 릴리즈 안내](docs/release.md)

Windows, macOS, Linux용 실행 파일은 별도 Python 설치 없이 사용할 수 있습니다. ChromeOS는 Linux 개발 환경(Crostini)에서 Linux용 실행 파일을 사용하세요.

PyQt6 기반 PDF·Word·이미지 다중 파일 병합 및 AES-256 암호화 도구입니다.

## 사용 방법

1. **파일 추가 ▾**에서 PDF / Word / 이미지 / 혼합 파일 여러 개를 선택하거나 목록에 끌어다 놓습니다.
2. 목록 내부 드래그 또는 ▲/▼ 버튼으로 순서를 변경합니다. 위에서 아래 순서대로 병합합니다.
3. 저장할 PDF 경로를 지정합니다.
4. 비밀번호를 자동 생성하거나 직접 입력합니다. 비밀번호 없이 저장할 수도 있습니다.
5. **PDF 저장**을 누릅니다.

Word(DOC, DOCX)는 LibreOffice를 사용해 PDF로 변환합니다. PDF와 이미지만 병합하면 LibreOffice가 필요하지 않습니다.

## 개발 환경에서 실행

일반 사용자는 [GitHub Releases](https://github.com/MiSo-13/pdf-helper/releases)에서 운영체제에 맞는 실행 파일을 다운로드하면 됩니다. 아래 명령은 소스 개발용입니다. Python 3.11 이상 및 Word 변환 시 LibreOffice가 필요합니다.

```bash
python -m venv .venv
pip install -r requirements.txt
python main.py
```

Windows에서는 가상환경 활성화 시 `.venv\\Scripts\\activate`, Linux/macOS에서는 `source .venv/bin/activate`를 사용합니다.

## PDF 부가 기능

PDF 저장 전 접이식 **PDF 부가 기능** 영역을 펼쳐 원하는 옵션을 선택합니다. 접어도 적용 상태와 선택한 옵션 요약이 유지됩니다. 모든 옵션은 기본적으로 꺼져 있습니다.

- **무손실 용량 최적화**: 콘텐츠 스트림 압축 및 중복 객체 제거를 수행합니다. 이미지 해상도는 낮추지 않으며 용량 감소가 보장되지는 않습니다.
- **파일별 북마크**: 입력 파일명을 기준으로 각 문서의 첫 번째 포함 페이지에 북마크를 생성합니다.
- **페이지 번호**: 최종 병합 순서에 따라 하단 중앙에 `현재 / 전체` 번호를 추가합니다. 회전과 CropBox를 반영하며 흰색 배경의 번호가 기존 하단 콘텐츠를 가릴 수 있습니다.
- **페이지 추출**: PDF 한 개를 추가한 뒤 기존 페이지 편집창에서 원하는 범위를 지정하여 저장합니다.
- **분할 저장**: 지정한 페이지 수마다 결과를 분할합니다. 예를 들어 `result.pdf`를 10페이지 단위로 분할하면 같은 폴더의 `result_split/part_0001.pdf` 등으로 저장합니다. 기존 분할 결과 폴더는 덮어쓰지 않으며 단일 `result.pdf` 파일도 변경하지 않습니다. 페이지 번호는 분할 전 전체 병합 순서를 유지하고, 암호화 설정은 모든 분할 파일에 적용됩니다. 북마크는 각 분할 파일에 포함된 대상 페이지만 유지될 수 있습니다.

분할 결과는 임시 폴더에 모두 작성한 뒤 최종 폴더로 이동합니다. 취소하면 임시 결과를 제거하며 최종 폴더를 공개하기 시작하면 취소할 수 없습니다. 최종 폴더가 동시에 생성되어도 기존 폴더를 덮어쓰지 않습니다. 안전한 원자적 폴더 이동을 지원하지 않는 파일시스템에서는 분할을 중단하므로 다른 저장 위치(ChromeOS에서는 Linux 파일 영역 등)를 선택하세요. 모든 변환 및 후처리는 로컬에서 수행합니다.

## 이미지 → PDF 변환 및 혼합 병합

- PNG, JPG, JPEG 파일을 파일 추가 메뉴, 드래그 앤 드롭, Ctrl+V 파일 경로 붙여넣기로 추가합니다. 대문자 확장자도 지원합니다.
- 이미지 하나당 A4 한 페이지를 만들고 EXIF 방향을 자동 적용합니다. 이미지 비율에 따라 세로/가로 A4를 선택하며 원본 비율을 유지해 가운데 배치합니다. 투명 영역과 여백은 흰색입니다.
- 미리보기는 A4 배치 및 방향을 표시하며 원본 이미지의 방향 보정 후 픽셀 크기와 용량도 보여 줍니다.
- PNG는 변환된 RGB 픽셀을 Flate 무손실 압축하며, JPEG는 품질 95로 재인코딩합니다. EXIF 등 원본 메타데이터는 결과에 보존하지 않습니다. 변환 시 긴 변을 최대 3508px로 축소하며 작은 원본은 변환 전에 확대하지 않습니다.
- 한 변 20000px 또는 총 4000만 픽셀을 초과하는 이미지, 애니메이션 PNG(APNG), 잘못된 형식 및 손상된 파일은 변환을 중단합니다. 라이브러리 호출 중 취소는 호출 반환 후 반영될 수 있습니다.
- PDF·Word·이미지를 자유롭게 섞고 기존 목록 순서, PDF 페이지 편집, 결과 암호화, 작업 취소 기능을 사용합니다. 이미지 변환 자체에는 LibreOffice가 필요하지 않습니다.
- 이미지별 수동 회전·잘라내기, HEIC/GIF/TIFF/WebP, 여러 이미지를 한 페이지에 배치하기는 지원하지 않습니다.

## PDF 미리보기 및 파일 정보

- 목록에 파일 용량을 표시하고 PDF를 선택하면 오른쪽 미리보기에 현재 페이지와 전체 페이지 수를 표시합니다. 확인한 PDF의 페이지 수도 목록에 표시합니다.
- 이전/다음 버튼으로 페이지를 이동하고 −/+, 화면 맞춤 버튼으로 확대·축소합니다.
- 분할선으로 좌우 폭을 조절하거나 미리보기 체크박스를 해제해 작은 화면에서도 파일 목록을 넓게 사용할 수 있습니다.
- 열람 비밀번호가 필요한 PDF는 미리보기의 비밀번호 입력 버튼으로 열 수 있습니다. 확인된 비밀번호는 현재 앱의 해당 파일에 대해서만 메모리에 유지하고 병합에 재사용합니다. 파일 제거 또는 앱 종료 시 해당 참조를 정리합니다. JSON/로그에 저장하지 않습니다.
- 페이지는 선택한 한 장만 렌더링하며 빠른 선택 변경 시 이전 렌더링 결과를 무시합니다. 렌더링 크기를 제한해 Chromebook 등의 메모리 사용을 줄입니다.
- 미리보기는 PDFium(pypdfium2)을 사용하고 기존 병합은 pypdf로 유지합니다. 미리보기가 실패해도 병합 기능은 계속 사용할 수 있습니다.
- Word 문서 미리보기와 결과 PDF 미리보기는 아직 지원하지 않습니다. 메인 미리보기는 원본 기준이며 편집된 페이지의 회전과 순서는 페이지 편집창에서 확인합니다.

## PDF 페이지 편집

1. 파일 목록에서 PDF를 선택하고 **선택 PDF 페이지 편집** 버튼을 누르거나 PDF 항목을 더블클릭합니다. 암호화 PDF는 기존 열람 비밀번호로 먼저 열어야 합니다.
2. 편집창 왼쪽에 병합 순서와 원본 페이지 번호가 표시되고, 선택한 페이지의 미리보기가 오른쪽에 표시됩니다.
3. ▲/▼ 버튼으로 한 페이지의 순서를 바꿀 수 있습니다. Ctrl/Shift로 여러 페이지를 선택해 제외하거나 왼쪽/오른쪽으로 90도씩 회전할 수 있습니다. 최소 한 페이지는 유지해야 합니다.
4. 원본 페이지 범위에 `1-3, 5, 8-6`처럼 입력해 포함할 페이지와 순서를 한 번에 지정합니다. 역순 범위도 지원하며 중복·범위 초과는 허용하지 않습니다. 범위 적용 시 기존에 포함되던 페이지의 회전은 유지합니다. 전체 페이지 복원 버튼은 순서, 제외, 회전을 초기화합니다.
5. **편집 적용**을 눌러 병합 목록으로 돌아갑니다. 취소하면 이전에 적용했던 편집 계획을 그대로 유지합니다.
6. PDF 저장 시 문서별 편집 계획과 파일 목록 순서대로 병합하며, 기존 결과 PDF의 암호화 설정도 그대로 사용할 수 있습니다.

편집 내용은 앱 내 파일 목록에만 저장되며 원본 PDF를 수정하지 않습니다. 파일을 삭제하거나 앱을 종료하면 편집 계획은 사라집니다. 편집 이후 원본의 크기/수정 시간 또는 페이지 수가 달라지면 병합을 중단하고 다시 편집하도록 안내합니다. Word는 기존처럼 전체 문서를 변환해 병합합니다. 페이지 편집창은 단일 페이지 렌더링을 사용하며 썸네일 전체 생성, 페이지 간 드래그 정렬, 문서 간 페이지 교환은 지원하지 않습니다.

## 병합 진행률 및 작업 취소

- PDF 저장을 누르면 파일 목록에 대기, Word 변환 중, 이미지 PDF 변환 중, PDF 읽는 중, 비밀번호 입력 대기, 페이지 병합 중, 처리 완료 상태가 표시됩니다.
- 하단에 처리 완료 파일 수, 누적 병합 페이지 수, 현재 단계와 진행률이 표시됩니다. 진행률은 파일당 한 단계와 최종 저장 한 단계 기준으로 계산한 값이며 남은 시간이나 바이트 기준의 진행률은 아닙니다.
- 병합 중에는 파일 목록, 편집 및 저장 설정을 변경할 수 없습니다. **작업 취소** 버튼은 사용할 수 있습니다.
- 취소 요청은 협력적으로 처리합니다. Word 변환 프로세스는 취소를 주기적으로 확인하며, PDF 읽기·병합·암호화·쓰기 같은 라이브러리 호출 중에는 해당 호출이 반환된 후 취소될 수 있습니다.
- 최종 결과 파일 교체 직전까지 취소할 수 있습니다. 교체가 시작되면 취소 버튼을 비활성화하며, 취소가 완료되면 원본 및 기존 결과 파일을 보존하고 임시 파일을 정리합니다.
- 암호 입력창에서 취소해도 전체 병합이 중단됩니다. 병합 완료 또는 취소 후 기존 파일 목록과 페이지 편집 설정을 그대로 다시 사용할 수 있습니다.

## 암호화된 PDF 병합

1. 일반 PDF와 암호화된 PDF를 함께 추가하고 순서를 지정합니다.
2. 결과 PDF의 새 비밀번호를 지정하거나 자동 생성합니다. 비밀번호 없이 저장하려면 결과 암호화 체크박스를 해제합니다.
3. PDF 저장을 누르면 입력 파일의 암호 상태를 확인합니다. 열람 비밀번호가 필요한 문서는 파일명이 표시된 비밀번호 입력창이 열립니다.
4. 잘못된 비밀번호는 재입력할 수 있습니다. 같은 병합 작업에서 확인된 비밀번호는 다른 입력 PDF에도 먼저 시도합니다.
5. 입력창에서 취소하면 전체 병합을 중단합니다. 원본 파일 및 기존 출력 파일은 변경하지 않습니다.

입력 비밀번호는 현재 병합 작업의 메모리에서만 사용하고 설정 파일 및 로그에 별도로 저장하지 않습니다. 열람 암호를 모르는 PDF의 암호를 우회하거나 복구하는 기능은 제공하지 않습니다. 기존 ChromeOS/Crostini의 파일 선택 및 Ctrl+V 파일 추가 방식은 동일합니다.

## 운영체제 지원

GitHub Actions의 **다중 운영체제 빌드** 워크플로를 통해 Windows x64, macOS Intel/Apple Silicon, Linux x64/ARM64 빌드를 구성했습니다. ChromeOS에서는 Linux 개발 환경(Crostini)을 활성화한 후 Linux 실행 파일을 사용합니다. 실제 기기 호환성은 추가 확인이 필요합니다. Word 변환에는 각 기기의 LibreOffice 설치가 필요합니다.

## 주의사항

- 암호화된 입력 PDF도 병합할 수 있습니다. 열람 비밀번호가 있는 경우 올바른 기존 비밀번호가 필요합니다. 병합 권한이 있는 문서만 사용하세요.
- 열람 암호가 없는 암호화 PDF(예: 소유자 암호로 편집만 제한된 PDF)는 별도의 입력 없이 처리합니다.
- 결과 PDF의 새 비밀번호는 입력 PDF의 비밀번호와 별개이며, 기존 입력 암호를 결과에 계승하지 않습니다.
- 결과 파일은 입력 파일과 동일한 경로로 지정할 수 없습니다.
- Word 문서의 레이아웃은 LibreOffice 및 설치 글꼴에 영향을 받습니다.
- 암호는 자동 저장하지 않습니다. 생성된 암호는 사용자가 보관해야 합니다.
- 병합 중 실패하면 기존 결과 파일은 보존합니다.

## 테스트

```bash
pip install -r requirements-dev.txt
python -m compileall -q main.py pdf_helper tests
python -m pytest -q
```

자세한 구현 구조는 [docs/architecture.md](docs/architecture.md)에서 확인할 수 있습니다.

## 실행 시 자동 의존성 설치

앱 시작 시 LibreOffice를 자동 감지합니다. 이미 설치되었다면 아무 작업도 하지 않습니다.
설치되지 않은 경우 사용자 확인을 받은 뒤 지원되는 패키지 관리자를 통해 다운로드/설치를 시도합니다.

- Windows: winget (TheDocumentFoundation.LibreOffice)
- macOS: Homebrew cask (libreoffice)
- ChromeOS Crostini / Debian 계열 Linux: apt-get 및 pkexec (관리자 인증 필요)

패키지 관리자/인증 도구가 없거나 설치가 실패하면 수동 설치가 필요합니다.
설치에는 인터넷 연결이 필요하며 시스템 관리자 인증이 요청될 수 있습니다.
사용자가 설치를 거절해도 **PDF와 이미지의 병합은 정상적으로 사용할 수 있습니다.**
실행 파일의 Python/PyQt6/pypdf 라이브러리는 PyInstaller로 포함되며, 배포 파일 실행 시 pip 설치를 수행하지 않습니다.

## 운영체제별 수동 설치 안내

앱이 LibreOffice를 찾지 못하면 운영체제에 맞는 단계별 설치 방법을 보여줍니다.

- **Windows:** PowerShell에서 `winget install --id TheDocumentFoundation.LibreOffice --exact` 실행. winget이 없다면 공식 홈페이지에서 설치 파일을 내려받습니다.
- **macOS:** Homebrew 설치 환경이라면 `brew install --cask libreoffice`, 아니라면 공식 홈페이지의 macOS 설치 파일을 사용합니다.
- **ChromeOS(Crostini) / Debian / Ubuntu:** Linux 터미널에서 `sudo apt update` 다음 `sudo apt install -y libreoffice-writer`. 완료 후 `libreoffice --version`으로 확인합니다.

자동 설치가 불가능하거나 실패해도 수동 설치 절차를 안내하며, PDF와 이미지만 병합하는 기능은 계속 사용할 수 있습니다.

## 비정상 종료 진단 로그

실행할 때 자동으로 **앱 실행파일과 같은 폴더의 `logs/` 디렉터리**에 로그를 생성합니다.

- Windows: `PDF-Helper.exe` 옆 `logs/app.log`, `logs/crash.log`
- Linux / ChromeOS Crostini: `PDF-Helper` 옆 `logs/app.log`, `logs/crash.log`
- macOS: `PDF-Helper.app`가 있는 폴더의 `logs/` (앱 번들 외부)
- 소스 실행: 프로젝트 루트의 `logs/`

`app.log`에는 시작·종료, 파일 드롭, 목록 변경, 파일/저장 대화상자, 변환·병합과 스레드 상태, Qt 경고 및 Python 예외를 기록합니다. 로그는 2MB 단위로 순환 보관합니다. `crash.log`는 Python 네이티브 오류 진단을 위한 faulthandler 로그입니다.

디렉터리에 쓰기 권한이 없으면 로그 생성에 실패할 수 있으니 앱을 **사용자가 쓸 수 있는 폴더**에 배치하세요. 사용자 비밀번호와 PDF/Word 본문은 로그에 기록하지 않도록 설계했지만, 예외 및 Qt 메시지에 경로 등의 정보가 들어갈 수 있으므로 공유 전 확인하세요.

종료 현상을 재현한 뒤 `logs/app.log`의 마지막 부분과 `logs/crash.log`를 확인하면 문제 위치를 좁힐 수 있습니다.

## Crostini Wayland 연결 오류 대응

ChromeOS/Crostini에서 `The Wayland connection broke` 경고와 함께 앱이 종료되는 문제를 줄이기 위해
Crostini를 감지하고 X11 DISPLAY가 존재할 때 Qt의 `xcb` 백엔드를 사용합니다.
환경변수 `QT_QPA_PLATFORM`을 사용자가 명시한 경우 해당 설정을 유지합니다.
일반 Linux, Windows 및 macOS 플랫폼 선택에는 개입하지 않습니다.

문제가 반복된다면 다음 명령으로 우선 실행 경로를 확인할 수 있습니다.

```bash
QT_QPA_PLATFORM=xcb python main.py
```

이 설정은 X11/XWayland 서버와 Qt xcb 관련 라이브러리가 설치된 환경에서 동작합니다.
실행 시 `logs/app.log`의 `QT_PLATFORM_SELECTED` 이벤트를 확인하세요.

## ChromeOS/Crostini 파일 드래그 앤 드롭

Crostini에서 Wayland 연결 종료를 방지하기 위해 X11(xcb)을 사용하면 ChromeOS 파일 앱에서
X11 앱으로의 파일 드롭이 전달되지 않을 수도 있습니다.

- PDF Helper 파일 목록 또는 빈 창으로 PDF, DOC, DOCX, PNG, JPG, JPEG 파일을 끌어 놓을 수 있습니다.
- 드롭이 전달되지 않는 경우 **파일 추가 ▾ → PDF / Word / 이미지 한 번에 추가**를 사용하세요.
- Linux 파일 관리자가 파일 URL을 클립보드에 복사했다면 **클립보드에서 파일 추가**도 사용할 수 있습니다.
- ChromeOS의 기본 '파일' 앱에서 파일을 복사했을 때는 파일 URL이 클립보드에 전달되지 않을 수도 있습니다.
- 진단용 `logs/app.log`에는 `DRAG_ENTER`, `WINDOW_DRAG_ENTER`, `DROP_RECEIVED`, `PASTE_FILES` 이벤트를 기록합니다. 이벤트가 없으면 앱 바깥에서 전달되지 않은 것입니다.

## 마지막 저장 폴더 기억하기

앱 시작 시 실행 파일이 있는 폴더에 `data/config/settings.json`을 생성합니다.
Windows/Linux/ChromeOS(Crostini)에서는 실행 파일 옆에, macOS에서는 `.app`이 놓인 폴더에 생성됩니다.
소스(`python main.py`) 실행 시 프로젝트 루트에 생성합니다.

저장 위치를 선택하거나 경로를 직접 입력하면 마지막으로 지정한 **폴더**를 `last_output_directory` 키에 저장합니다.
다음에 파일을 추가하거나 저장 위치 선택창을 열 때 해당 폴더를 기본 위치로 사용합니다.
설정 파일이 손상되거나 기존 폴더가 삭제되었으면 기본값으로 복구하여 계속 사용할 수 있습니다.
설정 파일 쓰기 권한이 없는 폴더에서는 저장이 실패할 수 있습니다.

```json
{
  "last_output_directory": "/home/user/Documents",
  "last_input_directory": "/home/user/Downloads"
}
```

## 마지막 입력 폴더 기억하기

**파일 추가 ▾**로 PDF/Word/이미지 파일을 선택하면 그 파일이 들어 있는 폴더를 `last_input_directory`로 기록합니다. 다음에 **파일 추가**를 누르면 해당 폴더에서 선택창이 열립니다. 저장 위치(`last_output_directory`)와 별도로 보존됩니다.

ChromeOS 파일 관리자에서 X11(xcb) 앱으로 드래그가 전달되지 않는 경우 `logs/app.log`에 `DRAG_ENTER` 이벤트 자체가 나타나지 않을 수 있습니다. 이때는 파일 추가 메뉴를 사용하고 ChromeOS **Linux 파일** 위치에서 드래그가 가능한지도 확인해 주세요.

## ChromeOS 파일 복사 후 Ctrl+V로 추가

ChromeOS 파일 앱에서 PDF/Word/이미지 파일을 복사한 뒤 PDF Helper 창의 파일 목록을 클릭하고 **Ctrl+V**를 누르면 클립보드에 전달된 `text/uri-list` 파일을 목록에 추가합니다. 일반 텍스트가 복사돼 있다면 파일 추가는 실행하지 않습니다. 저장 경로나 비밀번호를 편집하는 입력칸에서는 일반 텍스트 붙여넣기를 유지합니다.

드래그 앤 드롭이 앱에 전달되는지 진단하기 위해 `QT_EVENT_PROBE`, `DRAG_ENTER`, `WINDOW_DRAG_ENTER` 로그를 기록합니다. 해당 로그가 전혀 없다면 Crostini의 X11 드래그 전달 경로를 추가로 조사해야 합니다.

## 앱 아이콘 (크림 소르시에르)

선택한 크림 소르시에르 길드 문양을 앱 창·실행 파일 아이콘으로 사용할 수 있습니다.
이미지 출처: [ClipartMax — Crime Sorcière Logo](https://www.clipartmax.com/middle/m2i8G6Z5A0H7H7d3_fairy-tail-crime-sorciere-guild-logo-by-elsid37-fairy-tail-crime-sorciere/).
원본은 **Personal Use**로 표시되므로 저작권자 허가 없이 공개 배포용 바이너리에 포함하지 마세요. 이미지와 변환 아이콘은 Git에 넣지 않으며 아래 명령으로 **로컬에서만** 생성합니다.

```bash
python -m pip install Pillow pyinstaller
python scripts/generate_app_icon.py
python main.py
# 실행 파일에 아이콘을 포함해 로컬 빌드
python scripts/build_with_icon.py
```

생성 경로: `assets/app-icon.png`, `assets/app-icon.ico`, `assets/app-icon.icns`.
PNG 파일이 있으면 소스 실행에서도 창 아이콘으로 표시됩니다. 로컬 빌드 스크립트는 Windows의 ICO, macOS의 ICNS, Linux의 PNG를 패키징하고, PNG를 실행 파일 내부에도 포함합니다.
일반 CI/Release 워크플로는 저작권 문제를 피하기 위해 이 문양을 자동으로 내려받거나 배포하지 않습니다.

### 릴리즈 안정화 및 ChromeOS 호환성

CI와 패키지 빌드는 `constraints-ci.txt`의 검증된 의존성 버전을 사용합니다. 소스 설치 허용 범위는 `requirements.txt`에 유지합니다. 동일 버전으로 개발 환경을 맞추려면 `python -m pip install -c constraints-ci.txt -r requirements-dev.txt`를 사용하세요.

Linux x64 빌드 환경은 Ubuntu 22.04(glibc 2.35), ARM64는 Ubuntu 24.04(glibc 2.39)입니다. 특히 최신 PyQt6/Qt6 ARM64 wheel은 glibc 2.39 이상이 필요하므로 Debian 12 기반 ARM64 Crostini에서 해당 실행 파일의 동작을 보장하지 않습니다. Linux 터미널에서 `uname -m`과 `ldd --version`으로 환경을 확인하세요. Linux x64/ARM64 패키지의 X11 실행을 CI에서 검사하되 실제 ChromeOS 파일 앱과의 통합 검증은 별도입니다.

Linux/Crostini에서 Qt의 `xcb` 플러그인 로딩이 실패하면 다음 시스템 라이브러리를 확인하세요.

```bash
sudo apt-get update
sudo apt-get install -y libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-shape0 libxcb-keysyms1 libxcb-icccm4
```
