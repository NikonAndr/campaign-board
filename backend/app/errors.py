from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import DatabaseError

# SQLSTATE -> (kod HTTP, komunikat dla błędu z więzu tabeli)
DB_ERRORS = {
    "23505": (409, "Taki wpis już istnieje"),               # unique_violation
    "23514": (422, "Nieprawidłowe dane"),                   # check_violation
    "23503": (422, "Powiązany obiekt nie istnieje"),        # foreign_key_violation
    "23502": (422, "Brakuje wymaganej wartości"),           # not_null_violation
    "22001": (422, "Za długi tekst"),                       # string_data_right_truncation
    "42501": (403, "Brak uprawnień"),                       # insufficient_privilege
    "P0002": (404, "Nie znaleziono"),                       # no_data_found
    "P0001": (409, "Operacja niedozwolona"),                # raise_exception
}

VALIDATION_MESSAGES = {
    "missing": "pole jest wymagane",
    "string_too_short": "za krótki tekst (min. {min_length})",
    "string_too_long": "za długi tekst (max {max_length})",
    "literal_error": "dozwolone wartości: {expected}",
    "int_parsing": "oczekiwano liczby całkowitej",
    "int_type": "oczekiwano liczby całkowitej",
    "greater_than_equal": "wartość musi być co najmniej {ge}",
    "bool_parsing": "oczekiwano true lub false",
    "date_from_datetime_parsing": "nieprawidłowa data (RRRR-MM-DD)",
    "date_parsing": "nieprawidłowa data (RRRR-MM-DD)",
    "string_type": "oczekiwano tekstu",
    "string_pattern_mismatch": "nieprawidłowy format",
    "list_type": "oczekiwano listy",
    "json_invalid": "nieprawidłowy JSON",
    "value_error": "nieprawidłowa wartość",
}


async def database_error(request: Request, exc: DatabaseError) -> JSONResponse:
    code = exc.sqlstate
    if code not in DB_ERRORS:
        return JSONResponse({"detail": "Błąd bazy danych"}, status_code=500)
    status, message = DB_ERRORS[code]
    # RAISE EXCEPTION z naszych procedur niesie własny komunikat po polsku
    if exc.diag.source_function == "exec_stmt_raise":
        message = exc.diag.message_primary
    return JSONResponse({"detail": message}, status_code=status)


async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    parts = []
    for err in exc.errors():
        field = ".".join(str(p) for p in err["loc"] if p not in ("body", "query", "path"))
        template = VALIDATION_MESSAGES.get(err["type"])
        message = template.format(**err.get("ctx", {})) if template else err["msg"]
        parts.append(f"{field}: {message}" if field else message)
    return JSONResponse({"detail": "; ".join(parts)}, status_code=422)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DatabaseError, database_error)
    app.add_exception_handler(RequestValidationError, validation_error)
