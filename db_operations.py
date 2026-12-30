import logging

import db

acq_logger = logging.getLogger('acq_iss')
settlement_pdf_logger = logging.getLogger('settlements_pdf')


def insert_acq_data(file_data):
    with db.get_conn() as cursor:
        try:
            cursor.executemany(f"""
                INSERT INTO FIMI_ACQ_FILE(
                    TERM_DATE, ID, RRN, MERCHANT, PAN, ISSUER, AMOUNT, CURRENCY, FILENAME, GEN_DATE, TRN_DATE, TRN_TIME
                )VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12)
            """, file_data)
        except Exception as e:
            acq_logger.error(f"{file_data[-1][-1]} | Error inserting data into FIMI_ACQ_FILE: {e}")
            return -1
    return 1


def insert_iss_data(file_data):
    with db.get_conn() as cursor:
        try:
            cursor.executemany(f"""
                INSERT INTO FIMI_ISS_FILE(
                    TERM_DATE, ID, RRN, MERCHANT, PAN, AMOUNT, CURRENCY, FILENAME, GEN_DATE, TRN_DATE, TRN_TIME
                )VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11)
            """, file_data)
        except Exception as e:
            acq_logger.error(f"{file_data[-1][-1]} | Error inserting data into FIMI_ISS_FILE: {e}")
            return -1
    return 1


def get_parsed_files(dir_files_list=None):
    with db.get_conn() as conn:
        conn.execute(f"""
            SELECT 
                filename
            FROM FIMI_FILE_PARSING_HIST
            WHERE status in ('1', '0')
            """
                     )
        res = conn.fetchall()
        if not res:
            return []
        res = [i[0] for i in res]
    return res


def insert_file_info(files_info):
    with db.get_conn() as conn:
        conn.executemany(f"""
            INSERT INTO FIMI_FILE_PARSING_HIST(
                FILENAME, FSIZE, CTIME, MTIME, LINE_COUNT, OP_OWNER, PMODE, STATUS, ERR_MSG, FUID
            ) VALUES(:1, :2, :3, :4, :5, :6, :7, :8, :9, :10)""",
                         files_info
                         )


def update_file_parsing_status(file_name, fuid, status):
    with db.get_conn() as cursor:
        try:
            cursor.execute(f"""
                UPDATE fimi_file_parsing_hist
                    SET status=:status,
                    UPDATED_AT=SYSDATE
                WHERE fuid=:fuid
            """, status=status, fuid=fuid)
        except db.DatabaseError as e:
            acq_logger.error(f"{file_name} | Failed while updating file status: {e}")
            return -1
    return 1


def update_file_parsing_status_pdf(file_name, fuid, status, cursor):
    try:
        cursor.execute(f"""
                UPDATE fimi_file_parsing_hist
                    SET status=:status,
                    UPDATED_AT=SYSDATE
                WHERE fuid=:fuid
            """, status=status, fuid=fuid)
    except db.DatabaseError as e:
        settlement_pdf_logger.error(f"{file_name} | Failed while updating file status: {e}")
        return -1
    return 1