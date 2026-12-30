import os
import uuid
from datetime import datetime

import pdfplumber

import db_operations


def file_metadata(directory):
    file_details = []
    dir_file_list = os.listdir(directory)
    parsed_files = db_operations.get_parsed_files(dir_file_list)
    with os.scandir(directory) as entries:
        for entry in entries:
            if entry.is_file() and entry.name not in parsed_files and entry.name.endswith('.pdf'):
                info = entry.stat()
                line_count, err_msg, pw_name = None, None, None
                fuid = uuid.uuid4().hex
                if os.name == 'posix':
                    import pwd
                    pw_name = pwd.getpwuid(info.st_uid).pw_name

                file_details.append((
                    entry.name, info.st_size,
                    datetime.fromtimestamp(info.st_ctime), datetime.fromtimestamp(info.st_mtime),
                    line_count, pw_name, info.st_mode, -1 if err_msg else 0, err_msg, fuid
                ))

            elif entry.is_file() and entry.name not in parsed_files and '.csv' == entry.name[-4:]:
                info = entry.stat()
                line_count, err_msg, pw_name = None, None, None
                fuid = uuid.uuid4().hex
                if os.name == 'posix':
                    import pwd
                    pw_name = pwd.getpwuid(info.st_uid).pw_name
                try:
                    with open(entry.path, 'r', encoding='UTF-8') as file:
                        line_count = sum(1 for _ in file)
                except Exception as e:
                    err_msg = str(e)
                # HEADERS: 'filename', 'fsize', 'ctime', 'mtime', 'line_count', 'op_owner', 'pmode', 'status', 'err_msg', fuid

                file_details.append((
                    entry.name, info.st_size,
                    datetime.fromtimestamp(info.st_ctime), datetime.fromtimestamp(info.st_mtime),
                    line_count, pw_name, info.st_mode, -1 if err_msg else 0, err_msg, fuid
                ))

    return file_details
