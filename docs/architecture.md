# 개발 안내

Python 3.11 이상이 필요합니다. CI 및 배포 빌드는 Python 3.12를 사용합니다.

## 실행 및 테스트

```bash
python -m venv .venv
```

Linux/macOS에서는 `source .venv/bin/activate`, Windows PowerShell에서는 `.venv\Scripts\Activate.ps1`로 가상환경을 활성화합니다.

```bash
python -m pip install -c constraints-ci.txt -r requirements-dev.txt
python main.py
python -m pytest -q
```

Linux/ChromeOS에서 Qt 시스템 라이브러리가 필요한 경우 [설치 안내](install.md#linux--chromeos)를 참고합니다. GUI가 없는 테스트 환경에서는 `QT_QPA_PLATFORM=offscreen`을 설정합니다.

## 모듈

| 파일 | 역할 |
| --- | --- |
| `main.py`, `platform_setup.py` | 앱 시작, 플랫폼 초기화 |
| `window.py`, `file_list.py`, `workers.py` | 메인 UI, 파일 목록, 작업 스레드 |
| `preview.py`, `preview_panel.py` | PDF/이미지 미리보기 |
| `page_plan.py`, `page_editor.py` | 페이지 편집 모델 및 UI |
| `service.py`, `image_conversion.py` | PDF 병합, Word 및 이미지 변환 |
| `pdf_utilities.py`, `output_publish.py` | PDF 후처리, 안전한 분할 저장 |
| `merge_control.py`, `conversion_process.py` | 진행률, 취소, 변환 프로세스 |
| `dependencies.py`, `install_guide.py` | LibreOffice 감지 및 설치 |
| `settings.py`, `diagnostics.py` | 로컬 설정 및 로그 |
| `app_icon.py` | 앱 아이콘 |

## 유지해야 할 동작

- 원본은 읽기 전용으로 다룬다. 단일 출력은 임시 파일에 작성한 뒤 `os.replace`로 교체하고, 분할 출력은 기존 폴더를 덮어쓰지 않는 원자적 이동으로 공개한다.
- 최종 저장 전까지 협력적 취소를 허용한다. 작업 스레드는 강제로 종료하지 않는다.
- 비밀번호는 메모리에서 처리하고 설정에 저장하지 않는다. 미리보기와 병합에 쓰는 입력 암호는 결과 암호와 구분한다.
- PDFium 호출은 직렬화하고 선택된 페이지만 렌더링한다. Qt 화면 객체는 GUI 스레드에서 생성한다.
- Word 변환에는 작업별 LibreOffice 프로필을 사용한다. 제한 시간은 120초다.
- Crostini의 X11 초기화, 비네이티브 파일 대화상자 및 파일 URL 붙여넣기 동작을 유지한다.

단일 실행 파일의 설정은 앱 옆 `data/config/settings.json`, 로그는 `logs/`에 저장한다. macOS는 앱 번들 외부에 저장한다. `.deb` 설치형은 XDG 사용자 설정·상태 폴더(기본 `~/.config/pdf-helper/`, `~/.local/state/pdf-helper/logs/`)를 사용한다.

새 기능은 별도 브랜치에서 작업하고 회귀 테스트와 함께 PR로 제출한다. 배포는 [릴리즈 절차](release.md)를 따른다.
