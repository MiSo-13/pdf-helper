# 배포 라이선스

현재 프로젝트 자체의 라이선스는 확정되지 않았습니다. 공개 저장소라는 사실만으로 소스의 재배포 권리가 부여되는 것은 아닙니다.

사용 중인 PyQt6의 GPL 배포판에 맞는 프로젝트 라이선스를 결정하거나 상용 라이선스 조건을 검토해야 합니다. 프로젝트 권리자의 승인 전에는 정식 바이너리 릴리즈를 발행하지 않습니다.

## 공개 전 확인

- [ ] 프로젝트 라이선스 확정 및 루트 `LICENSE` 추가
- [ ] 실제 배포된 Python/Qt/PDFium/Pillow/OpenSSL 등의 고지와 라이선스 확인
- [ ] 필요한 대응 소스(Corresponding Source), 빌드 스크립트 및 기타 배포 의무 충족
- [ ] 기존 공개 버전의 배포 조건 확인

`scripts/collect_release_licenses.py`는 설치된 주요 패키지의 버전, 고지 파일, 누락 항목을 플랫폼별 ZIP에 수집합니다. 이 자료는 전체 라이선스 검토나 대응 소스 제공을 대체하지 않습니다. LibreOffice는 별도 설치하며 배포 파일에 포함하지 않습니다.

릴리즈 워크플로의 LICENSE 존재 검사는 최소한의 발행 조건이며 법적 준수를 자동 판정하지 않습니다.

## 참고

- [PyQt / Riverbank](https://www.riverbankcomputing.com/software)
- [Riverbank 라이선스 FAQ](https://www.riverbankcomputing.com/commercial/license-faq)
- [Qt 라이선스](https://doc.qt.io/qt-6/licensing.html)
- [GPL v3](https://www.gnu.org/licenses/gpl-3.0.html)
- [PyInstaller 라이선스](https://www.pyinstaller.org/en/stable/license.html)
