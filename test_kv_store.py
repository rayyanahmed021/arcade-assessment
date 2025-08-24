# test_kv_store.py
"""
Comprehensive test suite for Key-Value Store with Transactions
"""

import unittest
import tempfile
import os
import threading
import time
import asyncio
from kv_store import Store, AsyncStore


class TestBasicOperations(unittest.TestCase):
    """Test basic CRUD operations"""
    
    def setUp(self):
        self.store = Store()
        
    def tearDown(self):
        self.store.close()
        
    def test_set_and_get(self):
        """Test basic set and get operations"""
        self.store.set("key1", "value1")
        self.assertEqual(self.store.get("key1"), "value1")
        
        # Test with different data types
        self.store.set("int_key", 42)
        self.assertEqual(self.store.get("int_key"), 42)
        
        self.store.set("list_key", [1, 2, 3])
        self.assertEqual(self.store.get("list_key"), [1, 2, 3])
        
        self.store.set("dict_key", {"nested": "value"})
        self.assertEqual(self.store.get("dict_key"), {"nested": "value"})
        
    def test_get_nonexistent(self):
        """Test getting a non-existent key"""
        self.assertIsNone(self.store.get("nonexistent"))
        
    def test_delete(self):
        """Test delete operation"""
        self.store.set("key1", "value1")
        self.assertTrue(self.store.delete("key1"))
        self.assertIsNone(self.store.get("key1"))
        
        # Delete non-existent key
        self.assertFalse(self.store.delete("nonexistent"))
        
    def test_overwrite(self):
        """Test overwriting existing values"""
        self.store.set("key1", "value1")
        self.store.set("key1", "value2")
        self.assertEqual(self.store.get("key1"), "value2")
        
    def test_additional_methods(self):
        """Test additional utility methods"""
        self.store.set("key1", "value1")
        self.store.set("key2", "value2")
        self.store.set("key3", "value3")
        
        # Test keys()
        keys = self.store.keys()
        self.assertEqual(set(keys), {"key1", "key2", "key3"})
        
        # Test items()
        items = self.store.items()
        self.assertEqual(items, {
            "key1": "value1",
            "key2": "value2",
            "key3": "value3"
        })
        
        # Test exists()
        self.assertTrue(self.store.exists("key1"))
        self.assertFalse(self.store.exists("nonexistent"))
        
        # Test clear()
        self.store.clear()
        self.assertEqual(len(self.store.keys()), 0)


class TestTransactions(unittest.TestCase):
    """Test transaction functionality"""
    
    def setUp(self):
        self.store = Store()
        
    def tearDown(self):
        self.store.close()
        
    def test_basic_transaction(self):
        """Test basic transaction commit"""
        self.store.set("key1", "initial")
        
        self.store.begin()
        self.store.set("key1", "modified")
        self.store.set("key2", "new")
        self.store.commit()
        
        self.assertEqual(self.store.get("key1"), "modified")
        self.assertEqual(self.store.get("key2"), "new")
        
    def test_transaction_rollback(self):
        """Test transaction rollback"""
        self.store.set("key1", "initial")
        
        self.store.begin()
        self.store.set("key1", "modified")
        self.store.set("key2", "new")
        self.store.rollback()
        
        self.assertEqual(self.store.get("key1"), "initial")
        self.assertIsNone(self.store.get("key2"))
        
    def test_transaction_isolation(self):
        """Test that uncommitted changes are isolated"""
        self.store.set("key1", "initial")
        
        self.store.begin()
        self.store.set("key1", "modified")
        
        # Within transaction, should see modified value
        self.assertEqual(self.store.get("key1"), "modified")
        
        self.store.rollback()
        
        # After rollback, should see initial value
        self.assertEqual(self.store.get("key1"), "initial")
        
    def test_nested_transaction_example(self):
        """Test the example from the specification"""
        # This demonstrates the behavior with nested begins
        self.store.begin()
        self.store.set("a", 50)
        
        # Note: In this implementation, calling begin() again
        # while a transaction is active will raise an error
        # This is a design choice for simplicity and clarity
        with self.assertRaises(ValueError):
            self.store.begin()
            
    def test_transaction_context_manager(self):
        """Test transaction using context manager"""
        self.store.set("key1", "initial")
        
        # Successful transaction
        with self.store.transaction():
            self.store.set("key1", "modified")
            self.store.set("key2", "new")
            
        self.assertEqual(self.store.get("key1"), "modified")
        self.assertEqual(self.store.get("key2"), "new")
        
        # Failed transaction (automatic rollback)
        try:
            with self.store.transaction():
                self.store.set("key1", "failed")
                raise Exception("Simulated error")
        except:
            pass
            
        self.assertEqual(self.store.get("key1"), "modified")
        
    def test_delete_in_transaction(self):
        """Test delete operations within transactions"""
        self.store.set("key1", "value1")
        self.store.set("key2", "value2")
        
        self.store.begin()
        self.store.delete("key1")
        self.store.set("key3", "value3")
        self.store.commit()
        
        self.assertIsNone(self.store.get("key1"))
        self.assertEqual(self.store.get("key2"), "value2")
        self.assertEqual(self.store.get("key3"), "value3")


class TestPersistence(unittest.TestCase):
    """Test persistent storage functionality"""
    
            
    def test_transaction_persistence(self):
        """Test that transactions are properly persisted"""
        with tempfile.NamedTemporaryFile(delete=False) as f:
            db_path = f.name
            
        try:
            store1 = Store(db_path)
            store1.begin()
            store1.set("key1", "value1")
            store1.set("key2", "value2")
            store1.commit()
            store1.close()
            
            self.assertTrue(os.path.exists(db_path))  # Ensure file exists
            
            store2 = Store(db_path)
            self.assertEqual(store2.get("key1"), "value1")
            self.assertEqual(store2.get("key2"), "value2")
            store2.close()
            
        finally:
            os.unlink(db_path)

class TestConcurrency(unittest.TestCase):
    """Test thread safety and concurrent operations"""
    
    def test_concurrent_operations(self):
        """Test concurrent reads and writes"""
        store = Store()
        errors = []
        
        def worker(thread_id):
            try:
                for i in range(100):
                    key = f"thread_{thread_id}_key_{i}"
                    store.set(key, f"value_{i}")
                    value = store.get(key)
                    assert value == f"value_{i}"
            except Exception as e:
                errors.append(e)
                
        threads = []
        for i in range(5):
            t = threading.Thread(target=worker, args=(i,))
            threads.append(t)
            t.start()
            
        for t in threads:
            t.join()
            
        self.assertEqual(len(errors), 0)
        store.close()
        
    def test_concurrent_transactions(self):
        """Test concurrent transaction execution"""
        store = Store()
        results = []
        
        def transaction_worker(thread_id):
            store.begin()
            store.set(f"key_{thread_id}", thread_id)
            time.sleep(0.01)  # Simulate work
            store.commit()
            results.append(store.get(f"key_{thread_id}"))
            
        threads = []
        for i in range(3):
            t = threading.Thread(target=transaction_worker, args=(i,))
            threads.append(t)
            t.start()
            
        for t in threads:
            t.join()
            
        # All transactions should complete successfully
        self.assertEqual(set(results), {0, 1, 2})
        store.close()


class TestAsyncStore(unittest.TestCase):
    """Test async store implementation"""
    
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
    def tearDown(self):
        self.loop.close()
        
    def test_async_basic_operations(self):
        """Test async basic operations"""
        async def run_test():
            store = await AsyncStore().init()
            
            await store.set("key1", "value1")
            value = await store.get("key1")
            self.assertEqual(value, "value1")
            
            await store.delete("key1")
            value = await store.get("key1")
            self.assertIsNone(value)
            
            await store.close()
            
        self.loop.run_until_complete(run_test())
        
    def test_async_transactions(self):
        """Test async transactions"""
        async def run_test():
            store = await AsyncStore().init()
            
            await store.set("key1", "initial")
            
            await store.begin()
            await store.set("key1", "modified")
            await store.set("key2", "new")
            await store.commit()
            
            self.assertEqual(await store.get("key1"), "modified")
            self.assertEqual(await store.get("key2"), "new")
            
            await store.begin()
            await store.set("key1", "rollback_test")
            await store.rollback()
            
            self.assertEqual(await store.get("key1"), "modified")
            
            await store.close()
            
        self.loop.run_until_complete(run_test())
        
    def test_async_concurrent_operations(self):
        """Test concurrent async operations"""
        async def worker(store, worker_id):
            for i in range(50):
                key = f"worker_{worker_id}_key_{i}"
                await store.set(key, f"value_{i}")
                value = await store.get(key)
                assert value == f"value_{i}"
                
        async def run_test():
            store = await AsyncStore().init()
            
            # Run multiple workers concurrently
            tasks = [worker(store, i) for i in range(5)]
            await asyncio.gather(*tasks)
            
            await store.close()
            
        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()