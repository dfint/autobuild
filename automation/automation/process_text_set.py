import codecs
import io
from collections.abc import Iterable
from pathlib import Path
from typing import cast

import alternative_encodings
import typer
from df_translation_toolkit.convert import hardcoded_po_to_csv
from df_translation_toolkit.utils.csv_utils import writer
from loguru import logger

from automation.models import Config, Context, LanguageInfo, SourceInfo
from automation.process_utils import (
    check_possibility_to_encode_translations,
    get_po_file_path,
    load_po_file,
    temporary_csv_path,
    validate_language_name,
)

alternative_encodings.register_all()


def process_text_set(
    *,
    csv_file_path: Path,
    language: LanguageInfo,
    context: Context,
    resource_name: str = "text_set",
) -> Iterable[tuple[str, str]]:
    logger.info(f"Processing {resource_name} resource")
    po_file_path = get_po_file_path(
        working_directory=context.working_directory,
        project_name=context.config.source.project,
        resource_name=resource_name,
        language_code=language.code,
    )
    po_data = load_po_file(file_path=po_file_path)
    if not po_data:
        logger.warning(f"Empty {resource_name} resource, skipping.")
        return []

    prepared_dictionary = list(hardcoded_po_to_csv.prepare_dictionary(po_data))
    if not prepared_dictionary:
        logger.warning(f"Empty filtered dictionary from {resource_name} resource, skipping.")
        return []

    logger.info(f"Filtered lines: {len(prepared_dictionary)=}")
    check_possibility_to_encode_translations(prepared_dictionary, language, resource_name)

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

    return prepared_dictionary


def process_text_set_only(language: LanguageInfo, context: Context) -> None:
    validate_language_name(language.name)
    translation_build_directory = context.working_directory / "translation_build"
    csv_text_set_directory = translation_build_directory / "csv_text_set" / language.name
    csv_text_set_directory.mkdir(parents=True, exist_ok=True)
    text_set_csv_file_path = csv_text_set_directory / "dfint_dictionary.csv"
    with temporary_csv_path(text_set_csv_file_path) as temporary_csv_file_path:
        process_text_set(
            csv_file_path=temporary_csv_file_path,
            language=language,
            context=context,
        )
    logger.info(f"{text_set_csv_file_path.relative_to(context.working_directory)} written")


app = typer.Typer()


@app.command()
def main(
    working_directory: Path,
    language_name: str,
    language_code: str,
    encoding: str,
    project: str = "dwarf-fortress-steam",
) -> None:
    try:
        validate_language_name(language_name)
    except ValueError as ex:
        raise typer.BadParameter(str(ex)) from ex

    context = Context(
        config=Config(source=SourceInfo(project=project), languages=[]),
        working_directory=working_directory,
    )
    language_info = LanguageInfo(name=language_name, code=language_code, encoding=encoding)
    process_text_set_only(language_info, context)


if __name__ == "__main__":
    app()
