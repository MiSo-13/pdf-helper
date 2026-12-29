"""순서가 지정된 PDF/Word 문서 병합 및 선택적 AES-256 암호화."""
from __future__ import annotations

import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence

from pypdf import PdfReader, PdfWriter

from .page_plan import PagePlan, file_signature
from .merge_control import MergeCancelled, MergeControl, MergeProgress
from .conversion_process import run_cancellable
from .image_conversion import IMAGE_SUFFIXES, convert_image_to_pdf
from .pdf_utilities import PdfOptions, add_page_number, optimize_pdf, save_split, split_destination

SUPPORTED_SUFFIXES = frozenset({".pdf", ".doc", ".docx"}) | IMAGE_SUFFIXES
PASSWORD_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def generate_password(length: int = 16) -> str:
    if length < 12:
        raise ValueError("비밀번호 길이는 12자 이상이어야 합니다.")
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))


def find_libreoffice() -> str:
    for name in ("libreoffice", "soffice"):
        found = shutil.which(name)
        if found:
            return found
    if os.name == "nt":
        for root in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)")):
            if root:
                candidate = Path(root) / "LibreOffice" / "program" / "soffice.exe"
                if candidate.is_file():
                    return str(candidate)
    if os.name == "posix":
        mac_path = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
        if mac_path.is_file():
            return str(mac_path)
    raise RuntimeError("Word 변환을 위해 LibreOffice 설치가 필요합니다.")


def convert_word_to_pdf(word_path: Path, work_dir: Path, *,
                        control: MergeControl | None = None) -> Path:
    word_path = Path(word_path).resolve()
    if word_path.suffix.lower() not in (".docx", ".doc"):
        raise ValueError("Word 파일은 .docx 또는 .doc 형식이어야 합니다.")
    if not word_path.is_file():
        raise FileNotFoundError(f"Word 파일이 없습니다: {word_path}")
    work_dir = Path(work_dir).resolve()
    profile = work_dir / "lo-profile"
    profile.mkdir(parents=True, exist_ok=True)
    output = work_dir / "converted"
    output.mkdir(parents=True, exist_ok=True)
    command = [
        find_libreoffice(), f"-env:UserInstallation={profile.as_uri()}",
        "--headless", "--convert-to", "pdf:writer_pdf_Export",
        "--outdir", str(output), str(word_path),
    ]
    try:
        if control is None:
            result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
        else:
            result = run_cancellable(command, control, timeout=120)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Word 변환 시간 초과: {word_path.name}") from exc
    if result.returncode != 0:
        raise RuntimeError(f"Word 변환 실패 ({word_path.name}): {(result.stderr or result.stdout).strip()[:500]}")
    converted = output / (word_path.stem + ".pdf")
    if not converted.is_file() or converted.stat().st_size == 0:
        raise RuntimeError(f"Word 변환 결과가 없습니다: {word_path.name}")
    return converted


PasswordRequest = Callable[[Path, bool], str | None]
PdfStatus = Callable[[Path, str], None]


def _open_input_pdf(
    target: Path,
    source: Path,
    cached_passwords: list[str],
    request_password: PasswordRequest | None,
    report_status: PdfStatus | None,
    checkpoint: Callable[[], None],
) -> PdfReader:
    """빈 열람 암호, 이번 병합에서 확인된 암호, 사용자 입력 순서로 확인한다."""
    checkpoint()
    reader = PdfReader(str(target), strict=False)
    try:
        checkpoint()

        def status(value: str) -> None:
            if report_status is not None and source.suffix.lower() == ".pdf":
                report_status(source, value)

        if not reader.is_encrypted:
            status("암호 없음")
            return reader

        if reader.decrypt(""):
            status("열람 암호 없음 (암호화)")
            return reader

        status("비밀번호 필요")
        for candidate in cached_passwords:
            checkpoint()
            if reader.decrypt(candidate):
                return reader

        if request_password is None:
            raise ValueError(f"입력 PDF 열람 비밀번호가 필요합니다: {source.name}")

        retry = False
        while True:
            checkpoint()
            candidate = request_password(source, retry)
            checkpoint()
            if candidate is None:
                raise MergeCancelled("입력 PDF 비밀번호 입력을 취소했습니다.")
            if candidate and reader.decrypt(candidate):
                if candidate not in cached_passwords:
                    cached_passwords.append(candidate)
                return reader
            retry = True
    except BaseException:
        reader.close()
        raise


def merge_documents(
    inputs: Sequence[str | Path],
    output_path: str | Path,
    password: str | None = None,
    *,
    request_password: PasswordRequest | None = None,
    report_status: PdfStatus | None = None,
    known_passwords: Sequence[str] = (),
    page_plans: Mapping[str | Path, PagePlan] | None = None,
    control: MergeControl | None = None,
    report_progress: Callable[[MergeProgress], None] | None = None,
    options: PdfOptions | None = None,
) -> int:
    """PDF/Word/이미지를 순서대로 병합하고 최종 교체 전까지 취소할 수 있다."""
    def checkpoint():
        if control is not None:
            control.checkpoint()

    options = options or PdfOptions()
    completed = 0
    total = len(inputs)
    pages = 0

    def progress(phase: str, index: int | None = None, source: Path | None = None):
        if report_progress is not None:
            report_progress(MergeProgress(phase, completed, total, pages, index, source))

    checkpoint()
    progress("validating")
    checkpoint()
    if not inputs:
        raise ValueError("병합할 파일을 하나 이상 추가하세요.")
    sources = [Path(value).expanduser().resolve() for value in inputs]
    destination = Path(output_path).expanduser().resolve()
    if password is not None and not password:
        raise ValueError("비밀번호가 비어 있습니다.")
    if not destination.parent.is_dir():
        raise FileNotFoundError("결과 파일을 저장할 폴더가 없습니다.")
    if destination in sources:
        raise ValueError("결과 파일은 입력 파일과 다른 경로여야 합니다.")
    if options.split_every:
        split_dir = split_destination(destination)
        if split_dir.exists() or split_dir.is_symlink():
            raise FileExistsError(f"분할 결과 폴더가 이미 있습니다: {split_dir}")
    for source in sources:
        checkpoint()
        if source.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError(f"지원하지 않는 파일 형식: {source.name}")
        if not source.is_file():
            raise FileNotFoundError(f"파일이 없습니다: {source}")

    plans = {Path(path).expanduser().resolve(): plan for path, plan in (page_plans or {}).items()}
    for source, plan in plans.items():
        checkpoint()
        if source not in sources or source.suffix.lower() != ".pdf":
            raise ValueError("페이지 편집은 병합 목록의 PDF에만 적용할 수 있습니다.")
        if file_signature(source) != plan.signature:
            raise ValueError(f"편집 이후 원본 PDF가 변경되었습니다. 페이지를 다시 편집하세요: {source.name}")

    writer = PdfWriter()
    cached_passwords: list[str] = list(dict.fromkeys(value for value in known_passwords if value))
    try:
        with tempfile.TemporaryDirectory(prefix="pdf-helper-") as tmp:
            # Word별 작업 폴더를 분리해 같은 파일명도 결과가 충돌하지 않도록 한다.
            for index, source in enumerate(sources):
                checkpoint()
                if source.suffix.lower() == ".pdf":
                    target = source
                elif source.suffix.lower() in IMAGE_SUFFIXES:
                    progress("converting_image", index, source)
                    checkpoint()
                    target = convert_image_to_pdf(source, Path(tmp) / str(index), control=control)
                else:
                    progress("converting", index, source)
                    checkpoint()
                    if control is None:
                        target = convert_word_to_pdf(source, Path(tmp) / str(index))
                    else:
                        target = convert_word_to_pdf(source, Path(tmp) / str(index), control=control)
                checkpoint()
                progress("reading", index, source)

                def ask_password(path, retry):
                    progress("password", index, source)
                    checkpoint()
                    value = request_password(path, retry)
                    checkpoint()
                    progress("reading", index, source)
                    return value
                # 비표준 PDF의 중복 키 등은 가능한 범위에서 복구해 읽는다.
                reader = _open_input_pdf(
                    target, source, cached_passwords,
                    ask_password if request_password is not None else None, report_status, checkpoint,
                )
                try:
                    checkpoint()
                    progress("appending", index, source)
                    checkpoint()
                    plan = plans.get(source)
                    start = len(writer.pages)
                    title = source.stem if options.bookmarks else None
                    if plan is None:
                        writer.append(reader, outline_item=title) if title else writer.append(reader)
                    else:
                        if len(reader.pages) != plan.source_count or file_signature(source) != plan.signature:
                            raise ValueError(f"편집 이후 원본 PDF가 변경되었습니다. 페이지를 다시 편집하세요: {source.name}")
                        start = len(writer.pages)
                        # pypdf의 append를 이용해 선택 페이지와 연결된 문서 구조를 유지한다.
                        writer.append(reader, pages=[page.index for page in plan.pages], outline_item=title)
                        for offset, page in enumerate(plan.pages):
                            checkpoint()
                            if page.rotation:
                                writer.pages[start + offset].rotate(page.rotation)
                finally:
                    reader.close()
                checkpoint()
                completed += 1
                pages = len(writer.pages)
                progress("file_done", index, source)
            checkpoint()
            page_count = len(writer.pages)
            if not page_count:
                raise ValueError("병합할 PDF 페이지가 없습니다.")
            if options.page_numbers:
                progress("numbering")
                for number, page in enumerate(writer.pages, 1):
                    checkpoint()
                    add_page_number(page, number, page_count)
            if options.split_every:
                progress("splitting")
                checkpoint()
                save_split(writer, destination, options, password, control, progress, checkpoint)
                progress("done")
                return page_count
            if options.compress:
                progress("compressing")
                optimize_pdf(writer, checkpoint)
            if password is not None:
                progress("encrypting")
                checkpoint()
                writer.encrypt(user_password=password, algorithm="AES-256")
            checkpoint()
            progress("writing")
            checkpoint()
            fd, staged = tempfile.mkstemp(prefix=".pdf-helper-", suffix=".pdf", dir=destination.parent)
            try:
                with os.fdopen(fd, "wb") as stream:
                    writer.write(stream)
                    checkpoint()
                    stream.flush()
                    os.fsync(stream.fileno())
                checkpoint()
                if control is not None:
                    control.begin_commit()
                progress("committing")
                os.replace(staged, destination)
            finally:
                if os.path.exists(staged):
                    os.unlink(staged)
            progress("done")
            return page_count
    finally:
        cached_passwords.clear()
        writer.close()


def create_merged_pdf(
    pdf_path: str | Path, word_path: str | Path,
    output_path: str | Path, password: str | None = None,
) -> int:
    """기존 두 파일 호출부 호환성 유지."""
    return merge_documents([pdf_path, word_path], output_path, password)
