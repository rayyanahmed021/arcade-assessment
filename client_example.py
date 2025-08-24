# client_example.py
"""
Example client demonstrating the Key-Value Store functionality
Both direct Python usage and REST API usage
"""

import requests
import json
from kv_store import Store
import time


def demo_basic_operations():
    """Demonstrate basic key-value operations"""
    print("\n" + "="*50)
    print("BASIC OPERATIONS DEMO")
    print("="*50)
    
    store = Store()
    
    # Set various data types
    print("\n1. Setting various data types:")
    store.set("string_key", "Hello, World!")
    store.set("integer_key", 42)
    store.set("float_key", 3.14159)
    store.set("list_key", [1, 2, 3, 4, 5])
    store.set("dict_key", {"name": "Alice", "age": 30, "city": "NYC"})
    print("✓ Set 5 different values")
    
    # Get values
    print("\n2. Getting values:")
    print(f"  string_key: {store.get('string_key')}")
    print(f"  integer_key: {store.get('integer_key')}")
    print(f"  dict_key: {store.get('dict_key')}")
    
    # Update existing key
    print("\n3. Updating existing key:")
    print(f"  Before: integer_key = {store.get('integer_key')}")
    store.set("integer_key", 100)
    print(f"  After: integer_key = {store.get('integer_key')}")
    
    # Delete operation
    print("\n4. Delete operation:")
    print(f"  Keys before delete: {store.keys()}")
    store.delete("float_key")
    print(f"  Keys after delete: {store.keys()}")
    
    # Non-existent key
    print("\n5. Getting non-existent key:")
    print(f"  non_existent: {store.get('non_existent')}")
    
    store.close()


def demo_transactions():
    """Demonstrate transaction functionality"""
    print("\n" + "="*50)
    print("TRANSACTIONS DEMO")
    print("="*50)
    
    store = Store()
    
    # Initial setup
    store.set("account_balance", 1000)
    store.set("account_status", "active")
    print(f"\nInitial state:")
    print(f"  Balance: ${store.get('account_balance')}")
    print(f"  Status: {store.get('account_status')}")
    
    # Successful transaction
    print("\n1. Successful transaction (transfer):")
    store.begin()
    current_balance = store.get("account_balance")
    store.set("account_balance", current_balance - 200)
    store.set("last_transaction", {"type": "withdrawal", "amount": 200})
    store.commit()
    print(f"  Balance after commit: ${store.get('account_balance')}")
    print(f"  Last transaction: {store.get('last_transaction')}")
    
    # Failed transaction (rollback)
    print("\n2. Failed transaction (rollback):")
    store.begin()
    store.set("account_balance", 0)
    store.set("account_status", "overdrawn")
    print(f"  Balance during transaction: ${store.get('account_balance')}")
    store.rollback()
    print(f"  Balance after rollback: ${store.get('account_balance')}")
    print(f"  Status after rollback: {store.get('account_status')}")
    
    # Transaction with context manager
    print("\n3. Transaction with context manager:")
    try:
        with store.transaction():
            store.set("account_balance", 600)
            store.set("transaction_count", 3)
            # Transaction commits automatically
        print(f"  Balance after auto-commit: ${store.get('account_balance')}")
    except Exception as e:
        print(f"  Transaction failed: {e}")
    
    # Nested transaction attempt (should fail)
    print("\n4. Nested transaction attempt:")
    try:
        store.begin()
        store.set("temp_key", "temp_value")
        store.begin()  # This should raise an error
    except ValueError as e:
        print(f"  Error (expected): {e}")
        store.rollback()
    
    store.close()


def demo_rest_api():
    """Demonstrate REST API usage"""
    print("\n" + "="*50)
    print("REST API DEMO")
    print("="*50)
    print("\nNote: Make sure the REST API server is running (python rest_api.py)")
    
    base_url = "http://localhost:3000"
    store_id = "demo_store"
    
    try:
        # Check if server is running
        response = requests.get(f"{base_url}/health", timeout=2)
        if response.status_code != 200:
            print("  ❌ Server not responding. Please start the REST API server.")
            return
    except requests.exceptions.RequestException:
        print("  ❌ Cannot connect to server. Please run: python rest_api.py")
        return
    
    print("  ✓ Server is running")
    
    # Create a store
    print(f"\n1. Creating store '{store_id}':")
    response = requests.post(f"{base_url}/stores/{store_id}")
    print(f"  Response: {response.json()}")
    
    # Set some values
    print("\n2. Setting values via REST API:")
    data_to_set = [
        ("user:1", {"name": "Alice", "email": "alice@example.com"}),
        ("user:2", {"name": "Bob", "email": "bob@example.com"}),
        ("config:app", {"version": "1.0", "debug": True})
    ]
    
    for key, value in data_to_set:
        response = requests.put(
            f"{base_url}/stores/{store_id}/keys/{key}",
            json={"value": value}
        )
        print(f"  Set {key}: {response.status_code}")
    
    # Get values
    print("\n3. Getting values:")
    response = requests.get(f"{base_url}/stores/{store_id}/keys/user:1")
    print(f"  user:1: {response.json()}")
    
    # List all keys
    print("\n4. Listing all keys:")
    response = requests.get(f"{base_url}/stores/{store_id}/keys")
    print(f"  Keys: {response.json()['keys']}")
    
    # Batch operations
    print("\n5. Batch operations with transaction:")
    batch_request = {
        "use_transaction": True,
        "operations": [
            {"type": "set", "key": "counter", "value": 1},
            {"type": "set", "key": "counter", "value": 2},
            {"type": "set", "key": "counter", "value": 3},
            {"type": "get", "key": "counter"}
        ]
    }
    response = requests.post(
        f"{base_url}/stores/{store_id}/batch",
        json=batch_request
    )
    print(f"  Final counter value: {response.json()['results'][-1]['value']}")
    
    # Search functionality
    print("\n6. Search for keys:")
    search_request = {"pattern": "user"}
    response = requests.post(
        f"{base_url}/stores/{store_id}/search",
        json=search_request
    )
    print(f"  Keys matching 'user': {list(response.json()['matches'].keys())}")
    
    # Export data
    print("\n7. Export all data:")
    response = requests.get(f"{base_url}/stores/{store_id}/export")
    data = response.json()['data']
    print(f"  Exported {len(data)} items")
    
    # Clean up
    response = requests.delete(f"{base_url}/stores/{store_id}")
    print(f"\n✓ Store '{store_id}' deleted")


def demo_concurrent_operations():
    """Demonstrate thread-safe concurrent operations"""
    print("\n" + "="*50)
    print("CONCURRENT OPERATIONS DEMO")
    print("="*50)
    
    import threading
    
    store = Store()
    results = []
    errors = []
    
    def worker(worker_id, num_operations):
        """Worker thread that performs operations"""
        try:
            for i in range(num_operations):
                key = f"worker_{worker_id}_item_{i}"
                value = f"value_{worker_id}_{i}"
                
                # Set value
                store.set(key, value)
                
                # Read it back
                retrieved = store.get(key)
                
                # Verify
                if retrieved != value:
                    errors.append(f"Mismatch for {key}")
                
                # Transaction test
                if i % 5 == 0:
                    store.begin()
                    store.set(f"{key}_tx", f"transaction_{i}")
                    store.commit()
                    
            results.append(f"Worker {worker_id} completed")
        except Exception as e:
            errors.append(f"Worker {worker_id} error: {e}")
    
    print("\nStarting 5 concurrent workers...")
    threads = []
    start_time = time.time()
    
    for i in range(5):
        t = threading.Thread(target=worker, args=(i, 20))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    elapsed = time.time() - start_time
    
    print(f"\nResults:")
    print(f"  Time elapsed: {elapsed:.2f} seconds")
    print(f"  Total keys created: {len(store.keys())}")
    print(f"  Successful workers: {len(results)}")
    print(f"  Errors: {len(errors)}")
    
    if errors:
        print("\nErrors encountered:")
        for error in errors[:5]:  # Show first 5 errors
            print(f"  - {error}")
    else:
        print("  ✓ All operations completed successfully!")
    
    store.close()


def demo_persistence():
    """Demonstrate data persistence"""
    print("\n" + "="*50)
    print("PERSISTENCE DEMO")
    print("="*50)
    
    db_file = "demo_persistent.db"
    
    # First session
    print(f"\n1. First session - storing data:")
    store1 = Store(db_file)
    store1.set("persistent_key", "This will survive!")
    store1.set("user_count", 42)
    store1.set("config", {"theme": "dark", "language": "en"})
    print(f"  Stored 3 items in {db_file}")
    store1.close()
    
    # Second session
    print(f"\n2. Second session - retrieving data:")
    store2 = Store(db_file)
    print(f"  persistent_key: {store2.get('persistent_key')}")
    print(f"  user_count: {store2.get('user_count')}")
    print(f"  config: {store2.get('config')}")
    store2.close()
    
    # Clean up
    import os
    os.remove(db_file)
    print(f"\n✓ Cleaned up {db_file}")


def main():
    """Run all demonstrations"""
    print("\n" + "="*60)
    print(" KEY-VALUE STORE WITH TRANSACTIONS - DEMO")
    print("="*60)
    
    demos = [
        ("Basic Operations", demo_basic_operations),
        ("Transactions", demo_transactions),
        ("Concurrent Operations", demo_concurrent_operations),
        ("Persistence", demo_persistence),
        ("REST API", demo_rest_api)
    ]
    
    for name, demo_func in demos:
        try:
            demo_func()
        except Exception as e:
            print(f"\n❌ Error in {name} demo: {e}")
    
    print("\n" + "="*60)
    print(" DEMO COMPLETE")
    print("="*60)
    print("\nReady for onsite interview discussions!")
    print("Topics to explore:")
    print("  - Code architecture and design decisions")
    print("  - Adding new features (TTL, pub/sub, etc.)")
    print("  - Performance optimizations")
    print("  - Distributed system extensions")
    print("  - Testing strategies")


if __name__ == "__main__":
    main()