import csv
import logging
from datetime import datetime

from db_operations import insert_acq_data, insert_iss_data, update_file_parsing_status

logger = logging.getLogger('acq_iss')
logger.setLevel(logging.INFO)

log_format = '[%(asctime)s] {%(pathname)s:%(lineno)d} : %(levelname)-8s : %(message)s'

console = logging.StreamHandler()
console.setLevel(logging.INFO)

formatter = logging.Formatter(log_format)
console.setFormatter(formatter)

file_handler = logging.FileHandler('logs/acq_iss.log')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(formatter)

logger.addHandler(console)
logger.addHandler(file_handler)


date_format = "%d.%m.%y %H:%M:%S"
gen_date_format = "%d.%m.%y"
acq_date_format = "%d.%m.%y %H:%M:%S"
oracle_date_format = "%Y-%m-%d %H:%M:%S"

ACQ_FIELDS = ["TERM_DATE", "ID", "RRN", "MERCHANT", "PAN", "ISSUER", "AMOUNT", "CURRENCY"]
ISS_FIELDS = ["TERM_DATE", "ID", "RRN", "MERCHANT", "PAN", "AMOUNT", "CURRENCY"]


def proceed_acq_iss_file(file_path, fuid):
    file_data = []
    file = file_path

    is_acq = True if "ORN_ACQ_" in file else False
    fields = ACQ_FIELDS if "ORN_ACQ_" in file else ISS_FIELDS

    try:
        with open(file, mode="r", encoding="utf-8") as csvfile:
            csv_reader = csv.reader(csvfile, delimiter=";")
            first_line = next(csv_reader, None)  # Skip header
            gen_date = first_line[0].split(' ')
            gen_data = datetime.strptime(gen_date[-2], gen_date_format)
            for row in csv_reader:
                if len(row) == len(fields) and row[0] not in ("Term Date", "TermDate"):
                    record_dict = dict(zip(fields, row))
                    hour_str = record_dict["TERM_DATE"] if not is_acq else record_dict["TERM_DATE"][:-3]
                    hour_str = hour_str.split(' ')[-1]
                    record_dict["TERM_DATE"] = (
                        datetime.strptime(
                            record_dict["TERM_DATE"][:-3] if is_acq else record_dict["TERM_DATE"],
                            date_format
                        )
                    )
                    if is_acq:
                        record_dict["MERCHANT"] = (
                            datetime.strptime(
                                record_dict["MERCHANT"][:-3],
                                date_format,
                            )
                        )

                    record_dict["AMOUNT"] = str(
                        record_dict["AMOUNT"]
                    ).replace(" ", "")
                    record_dict["AMOUNT"] = float(record_dict["AMOUNT"])
                    new_row = list(record_dict.values())
                    new_row.append(file.split('/')[-1])
                    new_row.append(gen_data)
                    tmp_val = record_dict["TERM_DATE"]
                    trn_date = tmp_val.date()
                    new_row.append(trn_date)
                    new_row.append(hour_str)
                    file_data.append(new_row)
        logger.info(f"{file} | Gathered data to insert! trns_count: {len(file_data)} ")
    except Exception as e:
        update_file_parsing_status(file, fuid, '-1')
        logger.error(f"Failed to parse file {file}: {e}")

    if file_data:
        logger.info(f"{file} | Inserting..")
        if "ORN_ACQ_" in file:
            res = insert_acq_data(file_data)
            logger.info(f"{file} | Insertion {'succeed' if res == 1 else 'failed'}: {len(file_data)}) rows")
            update_file_parsing_status(file, fuid, res)
        elif "ORN_ISS_" in file:
            res = insert_iss_data(file_data)
            logger.info(f"{file} | Insertion {'succeed' if res == 1 else 'failed'}: {len(file_data)}) rows")
            update_file_parsing_status(file, fuid, res)
        else:
            logger.info(f"{file} | Not ACQ nor ISS")
