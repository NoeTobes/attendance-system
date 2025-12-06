import sqlite3
import os
from sqlite3 import connect, Row

# ✅ PROPER DATABASE PATH
basedir = os.path.abspath(os.path.dirname(__file__))
database = os.path.join(basedir, "school.db")

# ✅ INITIALIZE DATABASE WITH TABLES
def init_database():
    conn = None
    try:
        conn = connect(database)
        cursor = conn.cursor()
        
        # Create students table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                idno TEXT PRIMARY KEY,
                lastname TEXT NOT NULL,
                firstname TEXT NOT NULL,
                course TEXT,
                level TEXT,
                image TEXT
            )
        ''')
        
        # Create attendance table with CASCADE delete
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                date DATE NOT NULL,
                time_in TIME NOT NULL,
                status TEXT DEFAULT 'Present',
                FOREIGN KEY (student_id) REFERENCES students(idno) ON DELETE CASCADE
            )
        ''')
        
        # Enable foreign keys
        cursor.execute("PRAGMA foreign_keys = ON")
        
        conn.commit()
        print("✅ Database initialized successfully!")
        
    except Exception as ex:
        print(f"❌ Database initialization error: {ex}")
    finally:
        if conn:
            conn.close()

# ✅ HELPER FUNCTIONS
def getprocess(sql: str, vals: list = None) -> list:
    if vals is None:
        vals = []
    try:
        conn = connect(database)
        conn.row_factory = Row
        cursor = conn.cursor()
        cursor.execute(sql, vals)
        data = cursor.fetchall()
        return [dict(row) for row in data]
    except Exception as ex:
        print(f"❌ Query error: {ex}")
        return []
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()

def postprocess(sql: str, vals: list = None) -> bool:
    if vals is None:
        vals = []
    try:
        conn = connect(database)
        cursor = conn.cursor()
        cursor.execute(sql, vals)
        conn.commit()
        return cursor.rowcount > 0
    except Exception as ex:
        print(f"❌ Execute error: {ex}")
        return False
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()

# ✅ SPECIFIC FUNCTIONS
def getall(table: str) -> list:
    sql = f"SELECT * FROM {table}"
    return getprocess(sql)

def getrecord(table: str, **kwargs) -> list:
    if not kwargs:
        return getall(table)
    
    keys = list(kwargs.keys())
    vals = list(kwargs.values())
    flds = [f"{key}=?" for key in keys]
    fields = " AND ".join(flds)
    sql = f"SELECT * FROM {table} WHERE {fields}"
    return getprocess(sql, vals)

def deleterecord(table: str, **kwargs) -> bool:
    if not kwargs:
        return False
    
    keys = list(kwargs.keys())
    vals = list(kwargs.values())
    flds = [f"{key}=?" for key in keys]
    fields = " AND ".join(flds)
    sql = f"DELETE FROM {table} WHERE {fields}"
    return postprocess(sql, vals)

def addrecord(table: str, **kwargs) -> bool:
    if not kwargs:
        return False
    
    keys = list(kwargs.keys())
    vals = list(kwargs.values())
    placeholders = ','.join(['?'] * len(keys))
    fields = ','.join(keys)
    sql = f"INSERT INTO {table}({fields}) VALUES({placeholders})"
    return postprocess(sql, vals)

def updaterecord(table: str, **kwargs) -> bool:
    if len(kwargs) < 2:
        return False
    
    keys = list(kwargs.keys())
    vals = list(kwargs.values())
    
    # First key is the WHERE condition (usually id/idno)
    where_key = keys[0]
    where_value = vals[0]
    
    # Remaining keys are fields to update
    set_keys = keys[1:]
    set_values = vals[1:]
    
    flds = [f"{key}=?" for key in set_keys]
    fields = ",".join(flds)
    
    sql = f"UPDATE {table} SET {fields} WHERE {where_key}=?"
    return postprocess(sql, set_values + [where_value])

# Initialize database on import
init_database()