import logging
from datetime import datetime

import pandas as pd

import db
from db_operations import update_file_parsing_status

logger = logging.getLogger('settlement')
logger.setLevel(logging.INFO)

log_format = '[%(asctime)s] {%(pathname)s:%(lineno)d} : %(levelname)-8s : %(message)s'

console = logging.StreamHandler()
console.setLevel(logging.INFO)

formatter = logging.Formatter(log_format)
console.setFormatter(formatter)

file_handler = logging.FileHandler('logs/settlement.log')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(formatter)

logger.addHandler(console)
logger.addHandler(file_handler)


def read_csv_with_error_handling(file_path):
    data = []
    errors = []
    with open(file_path, "r") as f:
        for line_num, line in enumerate(f, 1):
            try:
                row = line.strip().split(";")
                if not len(line) == 3 and not row[1] == 'of':
                    data.append(row)
            except Exception as e:
                errors.append((line_num, line, str(e)))
    return data, errors


def proceed_settlement(file_name, fuid):
    logger.info(f"{file_name} | PARSING STARTED")
    data, errors = read_csv_with_error_handling(file_name)

    if errors:
        update_file_parsing_status(file_name, fuid, '-1')
        logger.error(f"{file_name} | Malformed lines encountered:")
        for error in errors:
            logger.error(f"Line {error[0]}: {error[1]} -> {error[2]}")

    if not errors:
        batch_num = None
        batch_details_data = []
        table_a_data = []
        table_b_data = []
        table_sett_sum = []
        table_a_id, trn_type, bus_mode, classifier, report_time, oper_date = None, None, None, None, None, None

        logger.info(f"{file_name} | Gathering data to inserted")
        for row in data:
            if row[0] == "ORN" and row[1] == "Oper. date":
                extra_data = ';'.join(row)
                oper_date = datetime.strptime(row[2], "%d.%m.%Y")
                oper_date = oper_date.date()

            if row[0] and "Settelment details batch #" in row[0]:
                batch_num = int(row[1])
                report_time = datetime.strptime(row[3], "%d.%m.%Y %I:%M:%S %p")
                batch_details_data = [file_name, batch_num, report_time, oper_date]

            elif pd.notna(row[0]) and row[0].isdigit() and len(row) == 6:
                table_a_id = int(row[0])
                trn_type = row[1]
                bus_mode = row[3]
                classifier = row[-1]

                table_sett_sum.append([
                    table_a_id,
                    row[1],
                    float(row[2].replace(",", "")) if row[2] else None,
                    row[3],
                    int(row[4]),
                    row[5],
                    batch_num,
                    oper_date
                ])

                table_a_data.append([
                    table_a_id,
                    row[1],
                    float(row[2].replace(",", "")) if row[2] else None,
                    row[3],
                    int(row[4]),
                    row[5],
                    batch_num
                ])

            elif pd.notna(row[0]) and row[0].isdigit() and len(row) == 7:
                time_str = row[1]
                oper_time = time_str.split(' ')[-1]
                time_str = f"{time_str.split(' ')[0]}.{oper_date.year} {time_str.split(' ')[-1]}"
                time = datetime.strptime(time_str, "%d.%m.%Y %H.%M.%S")
                table_b_data.append([
                    int(row[0]),
                    time,
                    float(row[2].replace(',', '')) if row[2] else None,
                    int(row[3]),
                    float(row[4].replace(',', '')) if row[4] else None,
                    float(row[5].replace(',', '')) if row[5] else None,
                    float(row[6].replace(',', '')) if row[6] else None,
                    trn_type,
                    bus_mode,
                    classifier,
                    oper_date,
                    report_time.date() if report_time else None,
                    table_a_id,
                    oper_time
                ])

        logger.info(f"{file_name} | Start Inserting")

        res = 0
        with db.get_conn() as cursor:
            try:
                cursor.execute("""
                    INSERT INTO FIMI_BATCH(FILE_NAME, SETTLEMENT_DETAILS_BATCH_NUM, REPORT_GENERATION_TIME, OPER_DATE)
                    VALUES (:1, :2, :3, :4)
                """, batch_details_data)
                res = 1
            except db.DatabaseError as e:
                logger.error(f"{file_name} | Rollbacked! FIMI_BATCH. An error occurred while inserting: {e}")
                res = -1

            try:
                cursor.executemany("""
                    INSERT INTO FIMI_META_DATA(ID, TRANSACTION, AMOUNT, BUSINESS_MODE, BATCH_NUM, CLASSIFIER, BATCH_ID)
                    VALUES (:1, :2, :3, :4, :5, :6, :7)
                """, table_a_data)
                res = 1
            except db.DatabaseError as e:
                logger.error(f"{file_name} | Rollbacked! FIMI_META_DATA. An error occurred while inserting: {e}")
                res = -1

            try:
                cursor.executemany("""
                    INSERT INTO FIMI_SETTLEMENT_SUM(
                    ID, TRANSACTION, AMOUNT, BUSINESS_MODE, BATCH_NUM, CLASSIFIER, BATCH_ID, TRANSACTION_DATE)
                    VALUES (:1, :2, :3, :4, :5, :6, :7, :8)
                """, table_sett_sum)
                res = 1
            except db.DatabaseError as e:
                logger.error(f"{file_name} | Rollbacked! FIMI_SETTLEMENT_SUM. An error occurred while inserting: {e}")
                res = -1

            try:
                cursor.executemany("""
                    INSERT INTO FIMI_SETTLEMENT(
                        TWO_ID, TIME, ORIGINAL_AMOUNT, CURRENCY, AMOUNT, INTERCHANGE_FEE, PROCESSING_FEE, 
                        TRN_TYPE, BUSINESS_MODE, CLASSIFIER, OPER_DATE, GEN_DATE, META_DATA_ID, OPER_TIME)
                    VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13, :14)
                """, table_b_data)
                res = 1
            except db.DatabaseError as e:
                logger.error(f"{file_name} | Rollbacked! FIMI_SETTLEMENT. An error occurred while inserting: {e}")
                res = -1

            logger.info(f"{file_name} | Insertion {'succeed' if res == 1 else 'failed'}! meta_data: {len(table_a_data)}, settlement_trn: {len(table_b_data)}")
            update_file_parsing_status(file_name, fuid, res)

        logger.info(f"{file_name} | Batch Details: {batch_details_data}")
