import pdfplumber
import re

from datetime import datetime
import logging

from db_operations import update_file_parsing_status_pdf
import db

logger = logging.getLogger('settlements_pdf')
logger.setLevel(logging.INFO)

log_format = '[%(asctime)s] {%(pathname)s:%(lineno)d} : %(levelname)-8s : %(message)s'

console = logging.StreamHandler()
console.setLevel(logging.INFO)

formatter = logging.Formatter(log_format)
console.setFormatter(formatter)

file_handler = logging.FileHandler('logs/settlements_pdf.log')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(formatter)

logger.addHandler(console)
logger.addHandler(file_handler)


def proceed_settlement_pdf(path, file_name, fuid):
    with db.get_conn() as cursor:
        line_counter = 0
        pattern_1 = re.compile(r'(?<!TWO )ID')
        pattern_2 = re.compile(r'[a-z,A-Z]')

        found_id = False

        with pdfplumber.open(path) as pdf:
            result = 1
            head_lines = pdf.pages[0].extract_text().split('\n')
            head_line_0 = head_lines[0].split(' ')

            batch = head_line_0[4]
            gen_time = " ".join([head_line_0[8], head_line_0[9], head_line_0[10]]).replace('/', '.').replace(',', '.')
            oper_date = head_lines[2].split(' ')[2].replace('/', '.').replace(',', '.')

            for page in pdf.pages:
                for table in page.extract_tables():
                    for line in table:
                        if pattern_1.search(''.join(line)) and not found_id:
                            found_id = True
                            continue

                        if found_id:
                            meta_id = line[0]
                            transaction = line[1]
                            business_mode = line[3]
                            classifier = line[5]
                            found_id = False

                        if pattern_2.search(line[0]):
                            continue

                        if len(line) != 8:
                            logger.info(f'{line},Не соответствует длине листа в 8 ячеек.')
                            continue

                        current_time = datetime.now().strftime("%d.%m.%Y %I:%M:%S %p")

                        line.extend([
                            transaction,
                            business_mode,
                            classifier,
                            oper_date,
                            gen_time,
                            meta_id,
                            current_time
                        ])

                        try:
                            line[3] = float(re.sub(r',', '', line[3])) if line[3] else 0.0
                            line[5] = float(re.sub(r',', '', line[5])) if line[5] else 0.0
                            line[6] = float(re.sub(r',', '', line[6])) if line[6] else 0.0
                            line[7] = float(re.sub(r',', '', line[7])) if line[7] else 0.0
                        except ValueError as e:
                            logger.error(
                                f"{file_name} | Rollbacked! FIMI_SETTELMENTS_PDF. An error occurred with integer type: {e}")
                            result = -1
                            update_file_parsing_status_pdf(file_name, fuid, result, cursor)

                        try:
                            line[1] = datetime.strptime(line[1].split(' ')[0]
                                                        + '.' + str(oper_date.split('.')[2]) + ' '
                                                        + line[1].split(' ')[1],
                                                        "%d.%m.%Y %H.%M.%S").strftime("%d.%m.%Y %I:%M:%S %p")
                        except db.DatabaseError as e:
                            logger.error(
                                f"{file_name} | Rollbacked! FIMI_SETTELMENTS_PDF. An error occurred with date type: {e}")
                            result = -1
                            update_file_parsing_status_pdf(file_name, fuid, result, cursor)

                        line.append(line[1].split(' ')[1] + ' ' + line[1].split(' ')[2])
                        line_counter += 1
                        try:
                            cursor.execute('''
                                INSERT INTO FIMI_SETTELMENTS_PDF (
                                    TWO_ID, TIME, PAN,
                                    ORIGINAL_AMOUNT, CURRENCY, AMOUNT,
                                    INTERCHANGE_FEE, PROCESSING_FEE, TRN_TYPE,
                                    BUSINESS_MODE, CLASSIFIER, OPER_DATE,
                                    GEN_DATE, META_DATA_ID, CREATED_AT, OPER_TIME
                                )
                                VALUES (
                                    :1, TO_TIMESTAMP(:2, 'DD.MM.YYYY HH12:MI:SS AM'), 
                                    :3, :4, :5, :6, :7, :8, :9, :10, :11, 
                                    TO_DATE(:12, 'DD.MM.YYYY'),
                                    TO_DATE(:13, 'DD.MM.YYYY HH12:MI:SS AM'), :14, 
                                    TO_TIMESTAMP(:15, 'DD.MM.YYYY HH12:MI:SS AM'), :16
                                )
                            ''', line)

                        except db.DatabaseError as e:
                            logger.error(
                                f"{file_name} | Rollbacked! FIMI_SETTELMENTS_PDF. An error occurred while inserting: {e}")
                            result = -1
                            update_file_parsing_status_pdf(file_name, fuid, result, cursor)

               # logger.info(f'{path}, {page}')

            try:
                cursor.execute('''
                    INSERT INTO FIMI_PDF_FILES(
                        FILENAME, BATCH, GEN_DATE, OPER_DATE, CREATED_AT)
                        VALUES(:1, :2,  TO_DATE(:3, 'DD.MM.YYYY HH12:MI:SS AM'), TO_DATE(:4, 'DD.MM.YYYY'),
                         TO_TIMESTAMP(:5, 'DD.MM.YYYY HH12:MI:SS AM'))
                ''', [file_name, batch, gen_time, oper_date, datetime.now().strftime("%d.%m.%Y %I:%M:%S %p")])
            except db.DatabaseError as e:
                logger.error(
                    f"{file_name} | Rollbacked! FIMI_PDF_FILES. An error occurred while inserting: {e}")
                result = -1
                update_file_parsing_status_pdf(file_name, fuid, result, cursor)

        update_query = """
                UPDATE FIMI_FILE_PARSING_HIST
                SET LINE_COUNT = :line_counter
                WHERE FUID = :fuid
                """
        data = {
            'line_counter': line_counter,
            'fuid': fuid
        }
        try:
            cursor.execute(update_query, data)
        except db.DatabaseError as e:
            logger.error(
                f"{file_name} | Rollbacked! FIMI_PDF_FILES. An error occurred while inserting: {e}")
            result = -1
            update_file_parsing_status_pdf(file_name, fuid, result, cursor)

        logger.info(
            f"{file_name} | Insertion {'succeed' if result == 1 else 'failed'}!")

        update_file_parsing_status_pdf(file_name, fuid, result, cursor)
