# 라이선스

PDF Helper의 프로젝트 라이선스는 [GNU General Public License v3.0 only](../LICENSE) (SPDX: GPL-3.0-only)입니다. 무료로 이용할 수 있으며, 수정 및 재배포는 GPL 조건을 따릅니다. 외부 라이브러리는 각 라이선스가 적용됩니다.

프로젝트 소스와 빌드 스크립트는 [공식 저장소](https://github.com/MiSo-13/pdf-helper) 및 각 릴리즈의 Source code에서 확인할 수 있습니다.

## 실행 파일 배포 전 확인

- [x] 프로젝트 라이선스 및 루트 LICENSE 확정
- [ ] 새 릴리즈의 실제 플랫폼별 고지 파일과 네이티브 라이브러리 확인
- [ ] 해당 바이너리와 일치하는 대응 소스(Corresponding Source), 빌드 스크립트 및 기타 배포 의무 확인. 필요한 자료는 릴리즈와 함께 제공
- [ ] 기존 공개 버전의 배포 조건 확인

`THIRD-PARTY-LICENSES-*.zip`에는 설치 의존성 버전 및 고지 파일이 포함됩니다. 이 ZIP은 대응 소스 제공을 대체하지 않습니다. LibreOffice는 별도 설치하며 실행 파일에 포함되지 않습니다.

## 대응 소스 검토

릴리즈의 각 플랫폼 ZIP 안 `manifest.json`에 기록된 정확한 버전과 실제 네이티브 빌드를 기준으로 아래 원본을 확인합니다. 링크는 소스 검토의 출발점이며 해당 바이너리의 완전한 대응 소스를 보증하지 않습니다.

| 구성 요소 | 소스 및 라이선스 확인 위치 |
| --- | --- |
| PyQt6, PyQt6-sip | [Riverbank](https://www.riverbankcomputing.com/software/pyqt/), [PyQt6 소스 배포](https://pypi.org/project/PyQt6/#files), [PyQt6-sip 소스 배포](https://pypi.org/project/PyQt6-sip/#files) |
| Qt | [Qt 소스 저장소](https://code.qt.io/), [Qt 소스 아카이브](https://download.qt.io/archive/qt/), [Qt 라이선스](https://doc.qt.io/qt-6/licensing.html) |
| PyInstaller | [PyInstaller 소스와 릴리즈](https://github.com/pyinstaller/pyinstaller/releases), [라이선스](https://pyinstaller.org/en/stable/license.html) |
| Python, pypdf, PDFium, Pillow, cryptography | 플랫폼별 manifest의 프로젝트 URL 및 고지 파일, 실제 네이티브 의존성의 원본 |

Qt 및 PyQt의 배포 형태에 따른 소스 제공·재빌드 조건 등은 [GPL v3 제6조](https://www.gnu.org/licenses/gpl-3.0.html#section6) 및 해당 LGPL 조건을 기준으로 검토합니다. 고지 수집과 LICENSE 존재 검사만으로 법적 준수를 판정하지 않습니다.
