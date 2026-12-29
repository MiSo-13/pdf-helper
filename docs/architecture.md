# PDF Helper 아키텍처

## 구성

- `main.py`: PyQt6 QApplication 시작
- `pdf_helper/window.py`: 파일 선택 / 암호 옵션 / 비동기 작업 / 오류 메시지
- `pdf_helper/service.py`: LibreOffice 변환, pypdf 병합, AES-256 암호화
- `pdf_helper/preview.py`: PDFium 단일 페이지 렌더링, 픽셀 크기 제한, 네이티브 핸들 정리
- `pdf_helper/preview_panel.py`: QThreadPool 단일 작업 및 최신 요청 우선 처리, 페이지 이동, 화면 맞춤, 파일별 암호 세션
- `tests/test_service.py`: 서비스 로직 회귀 테스트

## 처리 순서

1. 원본 PDF / Word / 저장 위치를 검증한다.
2. 임시 디렉터리에서 LibreOffice를 별도 UserInstallation 프로필로 실행한다.
3. 변환된 PDF를 확인한다.
4. 입력 PDF는 비엄격 파싱으로 읽고, 암호화된 경우 빈 비밀번호 또는 사용자 제공 비밀번호로 복호화한 뒤 목록 순서대로 추가한다. 확인된 비밀번호는 해당 병합 작업에서만 재사용한다.
5. 결과 비밀번호가 지정된 경우 새 AES-256 암호화를 적용한다. 기존 입력 암호는 계승하지 않는다.
6. 출력 폴더에 임시 PDF 파일을 생성한다.
7. 최종 쓰기가 끝났을 때만 `os.replace`로 결과를 교체한다.

GUI는 `QThread`의 작업 객체를 이용해 변환 중에도 이벤트 루프가 블로킹되지 않도록 한다. 입력 비밀번호 요청은 GUI 스레드의 마스킹된 입력창으로 전달하며 작업 스레드만 대기한다. 입력 취소 시 전체 병합을 중단한다.
입력 문서 및 생성 PDF는 원격 서버에 전송하지 않는다.
비밀번호는 디스크의 앱 설정에 저장하지 않는다.

## 제한 및 추후 개선

- DOC/DOCX 변환은 LibreOffice 설치가 필수다.
- 열람 비밀번호가 필요한 PDF는 올바른 기존 비밀번호가 필요하다. 지원되지 않는 암호화 방식이나 손상된 PDF는 실패할 수 있다.
- 여러 PDF 및 Word를 목록 순서대로 병합한다.
- Qt offscreen 회귀 테스트와 별도로 실제 ChromeOS 및 LibreOffice 렌더링 검증이 필요하다.

## 미리보기 설계

PDFium 호출은 전역 Lock으로 직렬화한다. 작업 스레드는 RGB 바이트만 반환하며 GUI 스레드에서 QImage/QPixmap을 생성한다. 최대 1800px 변 및 약 300만 픽셀로 렌더링 크기를 제한하고 화면에서 확대·축소한다. 숨기거나 문서를 바꾸면 이미지를 해제하고 오래된 요청 결과를 버린다. 입력 PDF 비밀번호는 미리보기 성공 후 현재 파일에 한해 보관하고 병합 시 pypdf에서 다시 검증한다. Word 미리보기 및 문서 간 페이지 편집은 후속 과제다.

## 페이지 편집 설계

- `page_plan.py`: 불변 PagePlan 및 PageEdit 모델, 원본 기준 범위 해석, 삭제/이동/회전/복원 및 파일 크기·수정 시간 확인.
- `page_editor.py`: QAbstractListModel을 사용한 페이지 목록과 선택 페이지의 PDFium 미리보기. 전체 썸네일을 미리 만들지 않는다.
- `window.py`: Qt 기본 타입의 목록 항목 데이터에 편집 계획을 저장해 파일 순서 변경 시 계획도 함께 유지한다. 편집 취소 시 기존 계획은 유지하고 삭제 시 제거한다.
- `service.py`: 편집 계획을 저장 시 스냅샷으로 전달한다. 원본 페이지 수와 크기/mtime이 일치하는지 검사한 뒤 PdfWriter.append의 pages 인수로 페이지를 선택하고 결과 페이지에 상대 회전을 적용한다. Word 및 암호화 PDF의 기존 로직과 원자적 결과 저장을 유지한다.

## 병합 진행률 및 취소 설계

- `merge_control.py`: 불변 MergeProgress 이벤트와 Lock 기반 MergeControl. 취소 요청과 최종 파일 교체 시작을 상호 배타적으로 처리한다.
- `conversion_process.py`: 사용자 작업 전용 LibreOffice 프로세스를 실행하며 0.2초 단위 communicate timeout으로 취소를 확인한다. POSIX는 새 세션의 프로세스 그룹을 정리하고 Windows는 살아 있는 실행 프로세스 트리의 종료를 시도한다. 기존 전용 LibreOffice 프로필 및 120초 제한을 유지한다.
- `service.py`: 입력 검증, 파일 변환/읽기/암호 확인/추가, 결과 암호화/임시 저장 단계에서 체크포인트와 진행 이벤트를 제공한다. pypdf의 단일 호출 자체는 강제로 중단하지 않는다. 마지막 체크포인트 이후 취소 제어의 commit barrier를 통과해야 os.replace를 실행한다.
- `window.py`: MergeWorker에서 queued signal로 진행 상태를 전달하고 GUI는 입력 영역만 잠근다. 취소 버튼은 직접 스레드 안전 제어 객체에 요청하며 Worker의 이벤트 루프에 의존하지 않는다. 진행률은 완료한 파일 수와 최종 저장 한 단계를 기준으로 계산한다.

## 이미지 변환 설계

- `image_conversion.py`: Pillow로 실제 PNG/JPEG 형식과 단일 프레임, 픽셀 상한을 검증하고 EXIF 방향/투명도를 처리한다. 출력은 자동 방향 A4 한 페이지이며 PNG RGB 데이터는 Flate 압축, JPEG는 품질 95 재인코딩으로 저장한다. pypdf의 이미지 XObject 등록에는 기존 버전 범위의 _add_object를 사용하므로 회귀 테스트로 보호한다.
- `preview.py`, `preview_panel.py`: 선택된 이미지의 축소된 A4 배치 결과를 비동기 표시한다. PDF 페이지 편집은 PDF에만 활성화한다.
- `service.py`: 문서별 임시 폴더에 변환하고 기존 병합 및 협력적 취소 흐름을 유지한다. 이미지 디코딩/압축은 라이브러리 호출이 반환된 이후 취소를 확인한다.

## PDF 부가 기능 설계

- `pdf_utilities.py`: 불변 PdfOptions, 회전/CropBox를 반영한 페이지 번호 오버레이, 콘텐츠 스트림 및 중복 객체 최적화, 분할 저장.
- `service.py`: 선택된 입력 페이지를 병합한 뒤 전역 페이지 번호를 적용하고, 단일 저장 또는 분할 저장 경로를 선택한다. 입력 파일별 북마크는 append의 outline_item으로 추가한다.
- 분할은 제한된 임시 작업 폴더에 중간 PDF를 작성하고, 각 분할 파일을 독립적으로 생성/암호화한 다음 목적지와 같은 파일시스템의 임시 디렉터리를 최종 디렉터리로 rename한다. `output_publish.py`의 Linux renameat2(RENAME_NOREPLACE), macOS renamex_np(RENAME_EXCL), Windows no-replace rename으로 기존 대상과의 경합을 방지한다. 지원되지 않는 파일시스템에서는 덮어쓰기 방식으로 폴백하지 않는다. 취소 checkpoint와 commit barrier를 사용한다.
- `window.py`: 부가 기능 체크박스 및 분할 단위 입력, 결과 폴더 안내, 기존 작업 스레드 및 취소 흐름 재사용. 원본 파일에 쓰지 않는다.

## 릴리즈 안정화 구조

- `file_list.py`: 파일 목록, MIME 파일 입력, 드래그 순서 및 편집 계획. 기존 `window.FileList` import를 유지한다.
- `workers.py`: 병합/설치 작업 객체와 비밀번호 요청 및 진행 신호. `window.py`는 GUI 제어 및 작업 스레드 연결을 담당한다.
- 입력 PDF는 append 후 또는 읽기/암호 처리 실패 시 PdfReader.close()로 자원을 해제한다.
- 압축은 지원 버전의 인자명 차이를 확인하여 최신 API를 우선 사용한다.
- 창 종료 시 의존성 확인 타이머를 중지하고 모달 중 설치 확인을 연기한다. 페이지 편집 중 종료/병합 요청은 거부한다.
- CI 제약 파일로 핵심 버전을 고정하고 PR 패키징, X11 GUI smoke test와 핵심 기능 검사를 수행한다.
