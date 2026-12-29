# 배포 라이선스 검토

이 문서는 라이선스 부여 또는 법적 준수 완료 선언이 아니다. 프로젝트의 권리자가 공개 라이선스를 확정하고 실제 배포 구성요소를 검토하기 전에는 정식 바이너리 릴리즈를 발행하지 않는다.

## 프로젝트 라이선스 결정

현재 PyPI의 PyQt6 GPL 배포판을 사용한다. 공개 배포를 계속한다면 GPL-3.0 호환 방식(예: GPL-3.0-only)을 우선 검토한다. 비공개/독점 배포를 원한다면 Riverbank 상용 라이선스 및 Qt 라이선스 조건을 별도로 검토해야 한다. 공개 GitHub 저장소라는 사실만으로 제3자에게 프로젝트 사용·재배포 권리가 부여되는 것은 아니다.

- Riverbank: https://www.riverbankcomputing.com/software
- Riverbank 라이선스 FAQ: https://www.riverbankcomputing.com/commercial/license-faq
- Qt 라이선스: https://doc.qt.io/qt-6/licensing.html
- GPL v3: https://www.gnu.org/licenses/gpl-3.0.html
- PyInstaller 예외 조항: https://www.pyinstaller.org/en/stable/license.html

## 배포 후보 고지 및 소스 검토

플랫폼별 `THIRD-PARTY-LICENSES-<platform>.zip`에는 설치된 주요 Python 패키지의 라이선스 파일과 정확한 버전 및 누락 목록(manifest.json)이 포함된다. PDFium 네이티브 고지는 기존 검증을 유지한다. Python 및 macOS Intel 정적 OpenSSL의 고지도 발견되는 경우 수집한다.

이 ZIP은 검토 자료이며 완전한 고지/SBOM이나 Corresponding Source를 대체하지 않는다. Qt/Qt의 서드파티 구성요소, Python 런타임, OpenSSL, Pillow 및 PDFium의 네이티브 의존성 등 실제 번들 포함 여부를 운영체제별로 확인한다. 배포되는 정확한 소스 버전, 패치, 빌드 스크립트, 필요한 라이선스 전문과 저작권 고지, 적용되는 소스 제공/재연결 등 의무를 확인하고 충족한다. LibreOffice는 별도 설치되는 프로그램이며 이 패키지에 포함하지 않는다.

## 공개 승인 전

- [ ] 권리자가 프로젝트 라이선스를 결정하고 루트 LICENSE를 추가한다.
- [ ] 모든 플랫폼의 manifest 및 누락 고지를 검토하고 보완한다.
- [ ] 필요한 Corresponding Source 제공 방식 및 Qt 조건을 확인한다.
- [ ] 기존 공개 버전의 배포 조건도 검토한다.
- [ ] 라이선스 승인과 실제 기기 검사 후에만 정식 태그를 생성한다.

릴리즈 워크플로는 LICENSE가 없거나 태그가 앱 버전과 일치하지 않으면 공개를 중단한다. LICENSE 존재 검사는 최소한의 안전장치일 뿐이며 준수 여부를 자동 판정하지 않는다.
