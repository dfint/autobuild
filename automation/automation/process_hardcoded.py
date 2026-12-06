import codecs
import io
import re
from collections.abc import Iterable
from pathlib import Path
from typing import cast

import alternative_encodings
from df_translation_toolkit.convert import hardcoded_po_to_csv
from df_translation_toolkit.utils.csv_utils import writer
from loguru import logger

from automation.models import Context, LanguageInfo
from automation.process_utils import check_possibility_to_encode_translations, get_po_file_path, load_po_file

alternative_encodings.register_all()


def replace_unencodable_whitespace(translation: str, encoding: str) -> str:
    def encode_whitespace(match: re.Match[str]) -> str:
        whitespace = match[0]
        try:
            codecs.encode(whitespace, encoding=encoding)
        except UnicodeEncodeError:
            return " "
        return whitespace

    return re.sub(r"\s", encode_whitespace, translation)


def process_hardcoded(
    *,
    csv_file_path: Path,
    language: LanguageInfo,
    context: Context,
    resource_name: str,
) -> Iterable[tuple[str, str]]:
    logger.info(f"Processing {resource_name} resource")
    po_file_path = get_po_file_path(
        working_directory=context.working_directory,
        project_name=context.config.source.project,
        resource_name=resource_name,
        language_code=language.code,
    )
    po_data = load_po_file(file_path=po_file_path)
    warnings: list[str] = []
    sink = logger.add(
        warnings.append,
        level="WARNING",
        filter=hardcoded_po_to_csv.__name__,
        format="{message}",
    )
    try:
        prepared_dictionary = list(
            hardcoded_po_to_csv.prepare_dictionary(po_data, preserve_spaces=language.preserve_spaces),
        )
    finally:
        logger.remove(sink)

    warnings_path = csv_file_path.with_name("hardcoded_warnings.txt")
    if not prepared_dictionary:
        warnings_path.unlink(missing_ok=True)
        logger.warning(f"Empty {resource_name} resource, skipping.")
        return []

    if language.preserve_spaces:
        for index, (original, translation) in enumerate(prepared_dictionary):
            encodable_translation = replace_unencodable_whitespace(translation, language.encoding)
            if encodable_translation != translation:
                warnings.append(
                    f"\nProblematic pair: {original!r}, {translation!r}\nProblems:\n"
                    f" Warning: Whitespace unsupported by {language.encoding} replaced with ASCII spaces\n",
                )
                prepared_dictionary[index] = (original, encodable_translation)

    check_possibility_to_encode_translations(prepared_dictionary, language, resource_name)

    logger.info(f"Processed lines: {len(prepared_dictionary)=}")

    csv_data_buffer = io.StringIO(newline="")
    csv_writer = writer(csv_data_buffer)
    csv_writer.writerows(cast("Iterable[list[str]]", prepared_dictionary))
    csv_data_buffer.flush()
    csv_data_buffer.seek(0)

    with csv_file_path.open("wb") as csv_file:
        data = csv_data_buffer.read()
        csv_file.write(codecs.encode(data, encoding=language.encoding))
        logger.info(f"Written data size: {len(data)=}")
        assert len(data) > 0

    if warnings:
        warnings_path.write_text("".join(warnings).lstrip("\n"), encoding="utf-8")
    else:
        warnings_path.unlink(missing_ok=True)

    return prepared_dictionary
