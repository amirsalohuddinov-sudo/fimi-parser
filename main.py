import logging
import os

import config
import db_operations
from acq_iss_handler import proceed_acq_iss_file
from file_handler import file_metadata
from settlement import proceed_settlement
from settlement_pdf import proceed_settlement_pdf

os.makedirs('logs', exist_ok=True)

logger = logging.getLogger('main')
logger.setLevel(logging.INFO)

log_format = '[%(asctime)s] {%(pathname)s:%(lineno)d} : %(levelname)-8s - %(message)s'

console = logging.StreamHandler()
console.setLevel(logging.INFO)

formatter = logging.Formatter(log_format)
console.setFormatter(formatter)

file_handler = logging.FileHandler('logs/main.log')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(formatter)

logger.addHandler(console)
logger.addHandler(file_handler)


directory = config.FILES_PATH
logger.info(f"Parser started from main")

if not os.path.exists(directory):
    logger.error(f"Directory does not exist: {directory}")
    raise Exception("Directory does not exist")

if not os.path.isdir(directory):
    logger.error(f"The provided path is not a directory: {directory}")
    raise Exception("The provided path is not a directory")


files_info = file_metadata(config.FILES_PATH)
logger.info(f"Files to be inserted: {files_info}")
if files_info:
    db_operations.insert_file_info(files_info)
    logger.info("Parsing hist recorded")
    for file in files_info:
        file_name = file[0]
        if file_name.startswith('00000000') and file_name.endswith(".csv"):
            proceed_settlement(directory + "/" + file_name, file[-1])
        elif file_name.endswith(".csv") and (file_name.startswith("ORN_ACQ_") or file_name.startswith("ORN_ISS_")):
            proceed_acq_iss_file(directory + "/" + file_name, file[-1])
        elif file_name.endswith(".pdf"):
            proceed_settlement_pdf(directory + "/" + file_name, file_name, file[-1])
