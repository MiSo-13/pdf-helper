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
