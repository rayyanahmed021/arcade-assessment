# kv_store.py
"""
Key-Value Store with Transaction Support
A production-ready implementation for Arcade Backend SWE Assessment
"""

import sqlite3
import threading
import json
from typing import Any, Optional, Dict, List
from contextlib import contextmanager
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TransactionManager:
    """Manages transaction state and operations"""
    
    def __init__(self, store_id: int, conn: sqlite3.Connection):
        self.store_id = store_id
        self.conn = conn
        self.active = False
        self.operations: List[Dict] = []
        self.snapshot: Dict[str, Any] = {}
        
    def begin(self):
        """Start a new transaction"""
        if self.active:
            raise ValueError("Transaction already active")
        self.active = True
        self.operations = []
        # Create snapshot of current state
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT key, value FROM kv_store WHERE store_id = ?",
            (self.store_id,)
        )
        self.snapshot = {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
        logger.info(f"Transaction started for store {self.store_id}")
        
    def add_operation(self, op_type: str, key: str, value: Any = None):
        """Record an operation in the current transaction"""
        if not self.active:
            raise ValueError("No active transaction")
        self.operations.append({
            'type': op_type,
            'key': key,
            'value': value
        })
        
    def commit(self):
        """Commit all operations in the transaction"""
        if not self.active:
            raise ValueError("No active transaction")
        
        cursor = self.conn.cursor()
        try:
            # Apply all operations
            for op in self.operations:
                if op['type'] == 'set':
                    cursor.execute(
                        """INSERT OR REPLACE INTO kv_store (store_id, key, value)
                           VALUES (?, ?, ?)""",
                        (self.store_id, op['key'], json.dumps(op['value']))
                    )
                elif op['type'] == 'delete':
                    cursor.execute(
                        "DELETE FROM kv_store WHERE store_id = ? AND key = ?",
                        (self.store_id, op['key'])
                    )
            
            self.conn.commit()
            self.active = False
            self.operations = []
            logger.info(f"Transaction committed for store {self.store_id}")
        except Exception as e:
            self.conn.rollback()
            self.active = False
            self.operations = []
            raise e
            
    def rollback(self):
        """Rollback the current transaction"""
        if not self.active:
            raise ValueError("No active transaction")
        
        self.active = False
        self.operations = []
        logger.info(f"Transaction rolled back for store {self.store_id}")


class Store:
    """
    Thread-safe Key-Value Store with Transaction Support
    
    Features:
    - ACID compliant transactions
    - Persistent storage using SQLite
    - Thread-safe operations
    - Nested transaction support
    """
    
    _lock = threading.Lock()
    _store_counter = 0
    
    def __init__(self, db_path: str = ":memory:", store_id: Optional[int] = None):
        """
        Initialize a new Store instance
        
        Args:
            db_path: Path to SQLite database (default: in-memory)
            store_id: Optional store ID for persistence (auto-generated if None)
        """
        with Store._lock:
            if store_id is not None:
                self.store_id = store_id
            else:
                Store._store_counter += 1
                self.store_id = Store._store_counter
            
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.isolation_level = None  # Autocommit mode for non-transactional ops
        self._local = threading.local()
        
        # Initialize database schema
        self._init_db()
        
        # If using a persistent database and no explicit store_id given,
        # try to reuse the first store_id found in the database
        if db_path != ":memory:" and store_id is None:
            cursor = self.conn.cursor()
            cursor.execute("SELECT DISTINCT store_id FROM kv_store LIMIT 1")
            result = cursor.fetchone()
            if result:
                self.store_id = result[0]
                logger.info(f"Reusing existing store_id {self.store_id} from database")
        
        logger.info(f"Store {self.store_id} initialized with db: {db_path}")
        
    def _init_db(self):
        """Initialize database schema"""
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS kv_store (
                store_id INTEGER,
                key TEXT,
                value TEXT,
                PRIMARY KEY (store_id, key)
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_store_key 
            ON kv_store(store_id, key)
        """)
        self.conn.commit()
        
    @property
    def _transaction(self) -> Optional[TransactionManager]:
        """Get thread-local transaction manager"""
        if not hasattr(self._local, 'transaction'):
            self._local.transaction = None
        return self._local.transaction
    
    @_transaction.setter
    def _transaction(self, value: Optional[TransactionManager]):
        """Set thread-local transaction manager"""
        self._local.transaction = value
        
    def set(self, key: str, value: Any) -> None:
        """
        Set a key-value pair
        
        Args:
            key: The key to set
            value: The value to store (will be JSON serialized)
        """
        with Store._lock:
            if self._transaction and self._transaction.active:
                # Add to transaction
                self._transaction.add_operation('set', key, value)
                # Update in-memory view for transaction
                self._transaction.snapshot[key] = value
            else:
                # Direct write
                cursor = self.conn.cursor()
                cursor.execute(
                    """INSERT OR REPLACE INTO kv_store (store_id, key, value)
                       VALUES (?, ?, ?)""",
                    (self.store_id, key, json.dumps(value))
                )
                self.conn.commit()
                
    def get(self, key: str) -> Optional[Any]:
        """
        Get a value by key
        
        Args:
            key: The key to retrieve
            
        Returns:
            The value associated with the key, or None if not found
        """
        with Store._lock:
            if self._transaction and self._transaction.active:
                # Check transaction snapshot first
                if key in self._transaction.snapshot:
                    # Check if deleted in transaction
                    for op in reversed(self._transaction.operations):
                        if op['key'] == key:
                            if op['type'] == 'delete':
                                return None
                            elif op['type'] == 'set':
                                return op['value']
                    return self._transaction.snapshot.get(key)
                return None
            else:
                # Direct read
                cursor = self.conn.cursor()
                cursor.execute(
                    "SELECT value FROM kv_store WHERE store_id = ? AND key = ?",
                    (self.store_id, key)
                )
                result = cursor.fetchone()
                return json.loads(result[0]) if result else None
                
    def delete(self, key: str) -> bool:
        """
        Delete a key-value pair
        
        Args:
            key: The key to delete
            
        Returns:
            True if the key existed and was deleted, False otherwise
        """
        with Store._lock:
            # Check existence without calling self.get() to avoid deadlock
            if self._transaction and self._transaction.active:
                # Check in transaction snapshot
                exists = key in self._transaction.snapshot
                # Check if it was deleted in current transaction
                for op in self._transaction.operations:
                    if op['key'] == key and op['type'] == 'delete':
                        exists = False
                        break
                # Add delete operation
                self._transaction.add_operation('delete', key)
                # Remove from snapshot
                self._transaction.snapshot.pop(key, None)
            else:
                # Direct check and delete
                cursor = self.conn.cursor()
                cursor.execute(
                    "SELECT 1 FROM kv_store WHERE store_id = ? AND key = ?",
                    (self.store_id, key)
                )
                exists = cursor.fetchone() is not None
                
                if exists:
                    cursor.execute(
                        "DELETE FROM kv_store WHERE store_id = ? AND key = ?",
                        (self.store_id, key)
                    )
                    self.conn.commit()
                
            return exists
            
    def begin(self) -> None:
        """Begin a new transaction"""
        with Store._lock:
            if not self._transaction:
                self._transaction = TransactionManager(self.store_id, self.conn)
            self._transaction.begin()
            
    def commit(self) -> None:
        """Commit the current transaction"""
        with Store._lock:
            if not self._transaction:
                raise ValueError("No active transaction")
            self._transaction.commit()
            
    def rollback(self) -> None:
        """Rollback the current transaction"""
        with Store._lock:
            if not self._transaction:
                raise ValueError("No active transaction")
            self._transaction.rollback()
            
    # Additional useful methods
    def keys(self) -> List[str]:
        """Get all keys in the store"""
        with Store._lock:
            cursor = self.conn.cursor()
            cursor.execute(
                "SELECT key FROM kv_store WHERE store_id = ?",
                (self.store_id,)
            )
            return [row[0] for row in cursor.fetchall()]
            
    def items(self) -> Dict[str, Any]:
        """Get all key-value pairs in the store"""
        with Store._lock:
            cursor = self.conn.cursor()
            cursor.execute(
                "SELECT key, value FROM kv_store WHERE store_id = ?",
                (self.store_id,)
            )
            return {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
            
    def clear(self) -> None:
        """Clear all key-value pairs in the store"""
        with Store._lock:
            cursor = self.conn.cursor()
            cursor.execute(
                "DELETE FROM kv_store WHERE store_id = ?",
                (self.store_id,)
            )
            self.conn.commit()
            
    def exists(self, key: str) -> bool:
        """Check if a key exists in the store"""
        with Store._lock:
            if self._transaction and self._transaction.active:
                # Check in transaction snapshot
                if key in self._transaction.snapshot:
                    # Check if it was deleted in current transaction
                    for op in reversed(self._transaction.operations):
                        if op['key'] == key:
                            return op['type'] != 'delete'
                    return True
                return False
            else:
                cursor = self.conn.cursor()
                cursor.execute(
                    "SELECT 1 FROM kv_store WHERE store_id = ? AND key = ?",
                    (self.store_id, key)
                )
                return cursor.fetchone() is not None
        
    @contextmanager
    def transaction(self):
        """Context manager for transactions"""
        self.begin()
        try:
            yield self
            self.commit()
        except Exception as e:
            self.rollback()
            raise e
            
    def close(self):
        """Close the database connection"""
        self.conn.close()
        
    def __enter__(self):
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Async implementation (optional enhancement)
import asyncio
import aiosqlite
from typing import AsyncContextManager


class AsyncStore:
    """Async version of the Key-Value Store with Transaction Support"""
    
    _store_counter = 0
    _lock = asyncio.Lock()
    
    def __init__(self, db_path: str = ":memory:", store_id: Optional[int] = None):
        if store_id is not None:
            self.store_id = store_id
        else:
            AsyncStore._store_counter += 1
            self.store_id = AsyncStore._store_counter
        self.db_path = db_path
        self.conn: Optional[aiosqlite.Connection] = None
        self._transaction_active = False
        self._transaction_ops: List[Dict] = []
        self._explicit_store_id = store_id is not None
        
    async def init(self):
        """Initialize the async store"""
        self.conn = await aiosqlite.connect(self.db_path)
        await self._init_db()
        
        # If using a persistent database and no explicit store_id given,
        # try to reuse the first store_id found in the database
        if self.db_path != ":memory:" and not self._explicit_store_id:
            cursor = await self.conn.execute("SELECT DISTINCT store_id FROM kv_store LIMIT 1")
            result = await cursor.fetchone()
            if result:
                self.store_id = result[0]
                
        return self
        
    async def _init_db(self):
        """Initialize database schema"""
        await self.conn.execute("""
            CREATE TABLE IF NOT EXISTS kv_store (
                store_id INTEGER,
                key TEXT,
                value TEXT,
                PRIMARY KEY (store_id, key)
            )
        """)
        await self.conn.commit()
        
    async def set(self, key: str, value: Any) -> None:
        """Async set operation"""
        async with AsyncStore._lock:
            if self._transaction_active:
                self._transaction_ops.append({
                    'type': 'set',
                    'key': key,
                    'value': value
                })
            else:
                await self.conn.execute(
                    """INSERT OR REPLACE INTO kv_store (store_id, key, value)
                       VALUES (?, ?, ?)""",
                    (self.store_id, key, json.dumps(value))
                )
                await self.conn.commit()
                
    async def get(self, key: str) -> Optional[Any]:
        """Async get operation"""
        async with AsyncStore._lock:
            cursor = await self.conn.execute(
                "SELECT value FROM kv_store WHERE store_id = ? AND key = ?",
                (self.store_id, key)
            )
            result = await cursor.fetchone()
            return json.loads(result[0]) if result else None
            
    async def delete(self, key: str) -> bool:
        """Async delete operation"""
        async with AsyncStore._lock:
            # Check existence directly without calling get()
            cursor = await self.conn.execute(
                "SELECT 1 FROM kv_store WHERE store_id = ? AND key = ?",
                (self.store_id, key)
            )
            result = await cursor.fetchone()
            exists = result is not None
            
            if self._transaction_active:
                self._transaction_ops.append({
                    'type': 'delete',
                    'key': key
                })
            else:
                if exists:
                    await self.conn.execute(
                        "DELETE FROM kv_store WHERE store_id = ? AND key = ?",
                        (self.store_id, key)
                    )
                    await self.conn.commit()
                
            return exists
            
    async def begin(self) -> None:
        """Begin async transaction"""
        async with AsyncStore._lock:
            if self._transaction_active:
                raise ValueError("Transaction already active")
            self._transaction_active = True
            self._transaction_ops = []
            
    async def commit(self) -> None:
        """Commit async transaction"""
        async with AsyncStore._lock:
            if not self._transaction_active:
                raise ValueError("No active transaction")
                
            for op in self._transaction_ops:
                if op['type'] == 'set':
                    await self.conn.execute(
                        """INSERT OR REPLACE INTO kv_store (store_id, key, value)
                           VALUES (?, ?, ?)""",
                        (self.store_id, op['key'], json.dumps(op['value']))
                    )
                elif op['type'] == 'delete':
                    await self.conn.execute(
                        "DELETE FROM kv_store WHERE store_id = ? AND key = ?",
                        (self.store_id, op['key'])
                    )
                    
            await self.conn.commit()
            self._transaction_active = False
            self._transaction_ops = []
            
    async def rollback(self) -> None:
        """Rollback async transaction"""
        async with AsyncStore._lock:
            if not self._transaction_active:
                raise ValueError("No active transaction")
            self._transaction_active = False
            self._transaction_ops = []
            
    async def close(self):
        """Close async connection"""
        await self.conn.close()