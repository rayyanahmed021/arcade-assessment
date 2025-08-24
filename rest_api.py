# rest_api.py
"""
REST API layer for Key-Value Store using Flask
"""

from flask import Flask, request, jsonify, g
from flask_cors import CORS
from werkzeug.exceptions import BadRequest, NotFound
import json
import logging
from typing import Dict, Any
from kv_store import Store

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Store instances management
stores: Dict[str, Store] = {}


def get_store(store_id: str) -> Store:
    """Get or create a store instance"""
    if store_id not in stores:
        # Create persistent store with unique database file
        db_path = f"store_{store_id}.db"
        stores[store_id] = Store(db_path)
        logger.info(f"Created new store: {store_id}")
    return stores[store_id]


@app.errorhandler(Exception)
def handle_error(error):
    """Global error handler"""
    logger.error(f"Error: {str(error)}")
    
    if isinstance(error, BadRequest):
        return jsonify({"error": str(error)}), 400
    elif isinstance(error, NotFound):
        return jsonify({"error": str(error)}), 404
    elif isinstance(error, ValueError):
        return jsonify({"error": str(error)}), 400
    else:
        return jsonify({"error": "Internal server error"}), 500


# Health check endpoint
@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "healthy"}), 200


# Store management endpoints
@app.route('/stores', methods=['GET'])
def list_stores():
    """List all active stores"""
    return jsonify({
        "stores": list(stores.keys()),
        "count": len(stores)
    }), 200


@app.route('/stores/<store_id>', methods=['POST'])
def create_store(store_id: str):
    """Create a new store"""
    if store_id in stores:
        return jsonify({"error": "Store already exists"}), 409
    
    get_store(store_id)
    return jsonify({
        "message": f"Store '{store_id}' created successfully",
        "store_id": store_id
    }), 201


@app.route('/stores/<store_id>', methods=['DELETE'])
def delete_store(store_id: str):
    """Delete a store"""
    if store_id not in stores:
        raise NotFound(f"Store '{store_id}' not found")
    
    stores[store_id].close()
    del stores[store_id]
    
    return jsonify({
        "message": f"Store '{store_id}' deleted successfully"
    }), 200


# Key-Value operations
@app.route('/stores/<store_id>/keys/<key>', methods=['PUT'])
def set_value(store_id: str, key: str):
    """Set a key-value pair"""
    store = get_store(store_id)
    
    data = request.get_json()
    if data is None or 'value' not in data:
        raise BadRequest("Request body must contain 'value' field")
    
    store.set(key, data['value'])
    
    return jsonify({
        "message": "Value set successfully",
        "key": key,
        "value": data['value']
    }), 200


@app.route('/stores/<store_id>/keys/<key>', methods=['GET'])
def get_value(store_id: str, key: str):
    """Get a value by key"""
    store = get_store(store_id)
    value = store.get(key)
    
    if value is None:
        raise NotFound(f"Key '{key}' not found in store '{store_id}'")
    
    return jsonify({
        "key": key,
        "value": value
    }), 200


@app.route('/stores/<store_id>/keys/<key>', methods=['DELETE'])
def delete_value(store_id: str, key: str):
    """Delete a key-value pair"""
    store = get_store(store_id)
    deleted = store.delete(key)
    
    if not deleted:
        raise NotFound(f"Key '{key}' not found in store '{store_id}'")
    
    return jsonify({
        "message": f"Key '{key}' deleted successfully"
    }), 200


@app.route('/stores/<store_id>/keys', methods=['GET'])
def list_keys(store_id: str):
    """List all keys in a store"""
    store = get_store(store_id)
    keys = store.keys()
    
    return jsonify({
        "store_id": store_id,
        "keys": keys,
        "count": len(keys)
    }), 200


@app.route('/stores/<store_id>/items', methods=['GET'])
def get_all_items(store_id: str):
    """Get all key-value pairs in a store"""
    store = get_store(store_id)
    items = store.items()
    
    return jsonify({
        "store_id": store_id,
        "items": items,
        "count": len(items)
    }), 200


@app.route('/stores/<store_id>/clear', methods=['POST'])
def clear_store(store_id: str):
    """Clear all key-value pairs in a store"""
    store = get_store(store_id)
    store.clear()
    
    return jsonify({
        "message": f"Store '{store_id}' cleared successfully"
    }), 200


# Transaction endpoints
@app.route('/stores/<store_id>/transaction/begin', methods=['POST'])
def begin_transaction(store_id: str):
    """Begin a new transaction"""
    store = get_store(store_id)
    
    try:
        store.begin()
        return jsonify({
            "message": "Transaction started",
            "store_id": store_id
        }), 200
    except ValueError as e:
        raise BadRequest(str(e))


@app.route('/stores/<store_id>/transaction/commit', methods=['POST'])
def commit_transaction(store_id: str):
    """Commit the current transaction"""
    store = get_store(store_id)
    
    try:
        store.commit()
        return jsonify({
            "message": "Transaction committed",
            "store_id": store_id
        }), 200
    except ValueError as e:
        raise BadRequest(str(e))


@app.route('/stores/<store_id>/transaction/rollback', methods=['POST'])
def rollback_transaction(store_id: str):
    """Rollback the current transaction"""
    store = get_store(store_id)
    
    try:
        store.rollback()
        return jsonify({
            "message": "Transaction rolled back",
            "store_id": store_id
        }), 200
    except ValueError as e:
        raise BadRequest(str(e))


# Batch operations endpoint
@app.route('/stores/<store_id>/batch', methods=['POST'])
def batch_operations(store_id: str):
    """Execute batch operations (useful for testing transactions)"""
    store = get_store(store_id)
    
    data = request.get_json()
    if not data or 'operations' not in data:
        raise BadRequest("Request must contain 'operations' array")
    
    operations = data['operations']
    use_transaction = data.get('use_transaction', False)
    
    results = []
    
    try:
        if use_transaction:
            store.begin()
        
        for op in operations:
            op_type = op.get('type')
            
            if op_type == 'set':
                store.set(op['key'], op['value'])
                results.append({
                    "type": "set",
                    "key": op['key'],
                    "status": "success"
                })
            elif op_type == 'get':
                value = store.get(op['key'])
                results.append({
                    "type": "get",
                    "key": op['key'],
                    "value": value,
                    "status": "success"
                })
            elif op_type == 'delete':
                deleted = store.delete(op['key'])
                results.append({
                    "type": "delete",
                    "key": op['key'],
                    "deleted": deleted,
                    "status": "success"
                })
            else:
                results.append({
                    "type": op_type,
                    "status": "error",
                    "error": f"Unknown operation type: {op_type}"
                })
        
        if use_transaction:
            store.commit()
            
    except Exception as e:
        if use_transaction:
            store.rollback()
        raise e
    
    return jsonify({
        "results": results,
        "transaction": use_transaction
    }), 200


# Search endpoint (additional feature)
@app.route('/stores/<store_id>/search', methods=['POST'])
def search_keys(store_id: str):
    """Search for keys matching a pattern"""
    store = get_store(store_id)
    
    data = request.get_json()
    pattern = data.get('pattern', '')
    
    all_keys = store.keys()
    matching_keys = [k for k in all_keys if pattern in k]
    
    results = {}
    for key in matching_keys:
        results[key] = store.get(key)
    
    return jsonify({
        "pattern": pattern,
        "matches": results,
        "count": len(results)
    }), 200


# Export/Import endpoints (additional features)
@app.route('/stores/<store_id>/export', methods=['GET'])
def export_store(store_id: str):
    """Export all data from a store"""
    store = get_store(store_id)
    
    return jsonify({
        "store_id": store_id,
        "data": store.items()
    }), 200


@app.route('/stores/<store_id>/import', methods=['POST'])
def import_store(store_id: str):
    """Import data into a store"""
    store = get_store(store_id)
    
    data = request.get_json()
    if not data or 'data' not in data:
        raise BadRequest("Request must contain 'data' object")
    
    imported_count = 0
    for key, value in data['data'].items():
        store.set(key, value)
        imported_count += 1
    
    return jsonify({
        "message": f"Imported {imported_count} items",
        "store_id": store_id
    }), 200


@app.teardown_appcontext
def cleanup(error):
    """Cleanup on app context teardown"""
    pass


if __name__ == '__main__':
    # Run the Flask app
    app.run(host='0.0.0.0', port=3000, debug=True)