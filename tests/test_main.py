import os
import pytest
from datetime import datetime
from main import modify_result_dict, parse_files, prepare_result
import json
import uuid


@pytest.fixture
def test_files():
    files = []

    def _create_file(initial_content: str):
        filename = f"{uuid.uuid4()}.txt"
        files.append(filename)
        with open(filename, "w") as file:
            file.write(initial_content)
        return filename

    yield _create_file

    for file in files:
        os.remove(file)


class TestModifyResultDict:
    def test_add_new_url(self):
        """Тест добавления новой URL в результат"""
        result = {}
        request = {"url": "/test", "response_time": 100}

        modify_result_dict(request, result)

        assert "/test" in result
        assert result["/test"]["total"] == 1
        assert result["/test"]["response_time_sum"] == 100

    def test_update_existing_url(self):
        """Тест обновления существующей URL"""
        result = {"/test": {"total": 1, "response_time_sum": 100}}
        request = {"url": "/test", "response_time": 50}

        modify_result_dict(request, result)

        assert result["/test"]["total"] == 2
        assert result["/test"]["response_time_sum"] == 150


class TestParseFiles:
    def test_file_not_found(self):
        """Тест на несуществующий файл"""
        filename = f"{uuid.uuid4()}.txt"
        with pytest.raises(
            FileNotFoundError, match=f"File '{filename}' does not exist"
        ):
            parse_files([filename], None)

    def test_not_a_file(self):
        """Тест на директорию вместо файла"""
        with pytest.raises(ValueError, match="'tests' is not a file"):
            parse_files(["tests"], None)


class TestJsonParsing:
    def test_invalid_json(self, test_files):
        """Тест на невалидный JSON"""
        data = "invalid[]{json123"

        filename = test_files(data)

        with pytest.raises(ValueError, match="Invalid JSON") as exc_info:
            parse_files([filename], None)

    def test_missing_required_fields(self, test_files):
        """Тест на отсутствие обязательных полей"""
        data = {}

        filename = test_files(json.dumps(data))

        with pytest.raises(ValueError, match="Missing required fields") as exc_info:
            parse_files([filename], None)

        assert "@timestamp" in str(exc_info.value)
        assert "url" in str(exc_info.value)
        assert "response_time" in str(exc_info.value)

    def test_invalid_response_time_type(self, test_files):
        """Тест на неверный тип response_time"""
        data = {
            "@timestamp": "2023-01-01T10:00:00",
            "url": "http://test.com",
            "response_time": "slow",
        }

        filename = test_files(json.dumps(data))

        with pytest.raises(TypeError, match="Field 'response_time' must be number"):
            parse_files([filename], None)

    def test_invalid_timestamp_format(self, test_files):
        """Тест на неверный формат timestamp"""
        data = {
            "@timestamp": "invalid-date",
            "url": "http://test.com",
            "response_time": 100,
        }
        filename = test_files(json.dumps(data))

        with pytest.raises(TypeError, match="Field '@timestamp' must be timestamp"):
            parse_files([filename], None)


class TestSuccessParsing:
    def test_successful_parsing(self, test_files):
        """Тест успешного парсинга валидных данных"""
        data = {
            "@timestamp": "2023-01-01T10:00:00",
            "url": "http://test.com",
            "response_time": 100,
        }
        filename = test_files(json.dumps(data))

        assert parse_files([filename], None) == {
            "http://test.com": {"total": 1, "response_time_sum": 100}
        }

    def test_date_filtering(self, test_files):
        """Тест фильтрации по дате"""
        data1 = {
            "@timestamp": "2023-01-01T10:00:00",
            "url": "http://test.com",
            "response_time": 100,
        }
        data2 = {
            "@timestamp": "2023-02-02T10:00:00",
            "url": "http://test2.com",
            "response_time": 200,
        }
        filename = test_files(json.dumps(data1) + "\n" + json.dumps(data2))

        assert parse_files(
            [filename], datetime.strptime("2023-01-01", "%Y-%m-%d").date()
        ) == {"http://test.com": {"total": 1, "response_time_sum": 100}}

    def test_multiple_files(self, test_files):
        """Тест обработки нескольких файлов"""
        data1 = {
            "@timestamp": "2023-01-01T10:00:00",
            "url": "http://test1.com",
            "response_time": 100,
        }
        data2 = {
            "@timestamp": "2023-01-01T11:00:00",
            "url": "http://test2.com",
            "response_time": 200,
        }

        filename1 = test_files(json.dumps(data1))
        filename2 = test_files(json.dumps(data2))

        assert parse_files([filename1, filename2], None) == {
            "http://test1.com": {"total": 1, "response_time_sum": 100},
            "http://test2.com": {"total": 1, "response_time_sum": 200},
        }

    def test_no_files(self, test_files):
        """Тест без файлов"""
        result = parse_files([], None)
        assert result == {}

    def test_empty_file(self, test_files):
        """Тест пустого файла"""
        filename = test_files("")
        result = parse_files([filename], None)
        assert result == {}


class TestPrintResult:
    def test_print_result(self):
        """Тест вывода результатов"""
        result = {
            "/test1": {"total": 2, "response_time_sum": 0.8},
            "/test2": {"total": 1, "response_time_sum": 100},
        }

        prepared_result = prepare_result(result)

        assert "handler" in prepared_result
        assert "total" in prepared_result
        assert "avg_response_time" in prepared_result
        assert "/test1" in prepared_result
        assert "0.4" in prepared_result
