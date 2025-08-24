# Key-Value Store with Transactions

A production-ready implementation of a key-value store with ACID-compliant transactions, built for the Arcade Backend SWE assessment.

## Features

### Core Features
- **Key-Value Operations**: Set, Get, Delete operations with JSON serialization
- **ACID Transactions**: Full transaction support with begin, commit, and rollback
- **Persistence**: SQLite-based storage (configurable for in-memory or file-based)
- **Thread Safety**: Full concurrency support with thread-safe operations
- **REST API**: Complete RESTful API using Flask

### Additional Features
- **Async Support**: AsyncIO implementation for high-performance concurrent operations
- **Batch Operations**: Execute multiple operations in a single request
- **Context Managers**: Pythonic transaction handling with context managers
- **Search Functionality**: Pattern-based key searching
- **Export/Import**: Data migration capabilities
- **Multiple Stores**: Support for multiple isolated store instances
- **Dynamic Port Selection**: REST API can now bind to any available port when `port=0` is specified.

## Installation

### Requirements
```bash
# Python 3.8+ required
pip install -r requirements.txt
```

### Dependencies (requirements.txt)
```
flask
flask-cors
aiosqlite
pytest
requests
```

## Quick Start

### 1. Basic Usage (Python)

```python
from kv_store import Store

# Initialize store
store = Store()  # In-memory by default
# or
store = Store("mydata.db")  # Persistent storage

# Basic operations
store.set("name", "John Doe")
store.set("age", 30)
print(store.get("name"))  # "John Doe"

# Transactions
store.begin()
store.set("balance", 1000)
store.set("status", "active")
store.commit()

# Transaction with rollback
store.begin()
store.set("balance", 500)
store.rollback()  # Changes discarded
print(store.get("balance"))  # Still 1000

# Using context manager
with store.transaction():
    store.set("key1", "value1")
    store.set("key2", "value2")
    # Automatically commits on success, rolls back on exception
```

### 2. REST API Usage

#### Start the server:
```bash
python rest_api.py
```

The API will bind to `localhost:3000` by default. To bind to any available port, modify the `app.run()` call in `rest_api.py` to:
```python
app.run(host='0.0.0.0', port=0, debug=True)
```

#### API Examples:

```bash
# Create a store
curl -X POST http://localhost:3000/stores/mystore

# Set a value
curl -X PUT http://localhost:3000/stores/mystore/keys/name \
  -H "Content-Type: application/json" \
  -d '{"value": "John Doe"}'

# Get a value
curl http://localhost:3000/stores/mystore/keys/name

# Delete a key
curl -X DELETE http://localhost:3000/stores/mystore/keys/name

# List all keys
curl http://localhost:3000/stores/mystore/keys

# Begin transaction
curl -X POST http://localhost:3000/stores/mystore/transaction/begin

# Commit transaction
curl -X POST http://localhost:3000/stores/mystore/transaction/commit

# Rollback transaction
curl -X POST http://localhost:3000/stores/mystore/transaction/rollback

# Batch operations with transaction
curl -X POST http://localhost:3000/stores/mystore/batch \
  -H "Content-Type: application/json" \
  -d '{
    "use_transaction": true,
    "operations": [
      {"type": "set", "key": "user:1", "value": {"name": "Alice"}},
      {"type": "set", "key": "user:2", "value": {"name": "Bob"}},
      {"type": "get", "key": "user:1"}
    ]
  }'
```

### 3. Async Usage

```python
import asyncio
from kv_store import AsyncStore

async def main():
    store = await AsyncStore().init()
    
    await store.set("key", "value")
    value = await store.get("key")
    
    await store.begin()
    await store.set("key2", "value2")
    await store.commit()
    
    await store.close()

asyncio.run(main())
```

## Running Tests

```bash
# Run all tests
python -m pytest test_kv_store.py -v

# Run specific test categories
python -m pytest test_kv_store.py::TestBasicOperations -v
python -m pytest test_kv_store.py::TestTransactions -v
python -m pytest test_kv_store.py::TestConcurrency -v

# Run with coverage
python -m pytest test_kv_store.py --cov=kv_store --cov-report=html
```

## API Documentation

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| **Store Management** |
| GET | `/stores` | List all stores |
| POST | `/stores/{store_id}` | Create a new store |
| DELETE | `/stores/{store_id}` | Delete a store |
| **Key-Value Operations** |
| PUT | `/stores/{store_id}/keys/{key}` | Set a value |
| GET | `/stores/{store_id}/keys/{key}` | Get a value |
| DELETE | `/stores/{store_id}/keys/{key}` | Delete a key |
| GET | `/stores/{store_id}/keys` | List all keys |
| GET | `/stores/{store_id}/items` | Get all key-value pairs |
| POST | `/stores/{store_id}/clear` | Clear all data |
| **Transactions** |
| POST | `/stores/{store_id}/transaction/begin` | Begin transaction |
| POST | `/stores/{store_id}/transaction/commit` | Commit transaction |
| POST | `/stores/{store_id}/transaction/rollback` | Rollback transaction |
| **Additional Features** |
| POST | `/stores/{store_id}/batch` | Execute batch operations |
| POST | `/stores/{store_id}/search` | Search keys by pattern |
| GET | `/stores/{store_id}/export` | Export all data |
| POST | `/stores/{store_id}/import` | Import data |

