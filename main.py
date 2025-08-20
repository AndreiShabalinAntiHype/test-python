import argparse
import json
import tabulate
from datetime import date, datetime
from typing import List
import os


def modify_result_dict(request: dict, result: dict) -> None:
    url = request["url"]
    if url not in result:
        result[url] = {"total": 1, "response_time_sum": request["response_time"]}
    else:
        result[url]["total"] += 1
        result[url]["response_time_sum"] += request["response_time"]


def parse_files(filenames: List[str], arg_date: date | None) -> dict:
    result = {}
    for filename in filenames:
        if not os.path.exists(filename):
            raise FileNotFoundError(f"File '{filename}' does not exist")

        if not os.path.isfile(filename):
            raise ValueError(f"'{filename}' is not a file")

        with open(filename, "r") as file:
            lines = file.readlines()
            for line_index, line in enumerate(lines, 1):
                try:
                    request = json.loads(line)
                except json.JSONDecodeError as e:
                    raise ValueError(
                        f"Invalid JSON: {e} at file {filename} at line {line_index + 1}"
                    )

                required_fields = ["@timestamp", "url", "response_time"]

                if not all(
                    key in request for key in ["@timestamp", "url", "response_time"]
                ):
                    raise ValueError(
                        f"Missing required fields {", ".join(list(required_fields - request.keys()))} in file {filename}, line {line_index + 1}"
                    )

                if not isinstance(request["response_time"], (int, float)):
                    raise TypeError(
                        f"Field 'response_time' must be number in {filename}, line {line_index}"
                    )

                try:
                    date = datetime.fromisoformat(request["@timestamp"]).date()
                except ValueError as e:
                    raise TypeError(
                        f"Field '@timestamp' must be timestamp in {filename}, line {line_index}"
                    )
                if arg_date is None or (arg_date is not None and arg_date == date):
                    modify_result_dict(request=request, result=result)
    return result


def prepare_result(result: dict) -> str:
    headers = ["handler", "total", "avg_response_time"]
    table = [
        [
            key,
            result[key]["total"],
            round(result[key]["response_time_sum"] / result[key]["total"], 3),
        ]
        for key in result.keys()
    ]
    return tabulate.tabulate(table, showindex="always", headers=headers)


def main():
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--file", nargs="*", required=True)
        parser.add_argument("--report", required=True)
        parser.add_argument("--date")
        args = parser.parse_args()
        files = args.file
        arg_date = (
            datetime.strptime(args.date, "%Y-%m-%d").date()
            if args.date is not None
            else None
        )
        print(prepare_result(parse_files(files, arg_date)))
    except Exception as e:
        print(e)


if __name__ == "__main__":
    main()
