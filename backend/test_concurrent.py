#!/usr/bin/env python3
"""
Load testing script for WebSocket server
Tests concurrent connections and message throughput
"""

import asyncio
import json
import time
from datetime import datetime
import websockets


async def client_session(client_id: int, num_messages: int = 10):
    """Simulate a client connection"""
    uri = "ws://localhost:8765"

    try:
        async with websockets.connect(uri) as websocket:
            print(f"Client {client_id}: Connected")

            # Receive welcome message
            welcome = await websocket.recv()
            print(f"Client {client_id}: {json.loads(welcome)['content']}")

            # Send messages
            for i in range(num_messages):
                message = {
                    'type': 'message',
                    'content': f'Message {i+1} from client {client_id}',
                    'sender': f'Client-{client_id}'
                }
                await websocket.send(json.dumps(message))

                # Receive broadcast
                response = await websocket.recv()
                data = json.loads(response)

                await asyncio.sleep(0.1)  # Small delay between messages

            # Request server stats
            await websocket.send(json.dumps({'type': 'stats'}))
            stats = await websocket.recv()

            if client_id == 1:  # Only print stats once
                print(f"\nServer Stats: {json.loads(stats)['data']}")

            print(f"Client {client_id}: Completed")

    except Exception as e:
        print(f"Client {client_id}: Error - {e}")


async def stress_test(num_clients: int = 10, messages_per_client: int = 5):
    """Run stress test with multiple concurrent clients"""
    print(f"\n{'='*60}")
    print(f"Starting stress test:")
    print(f"  - Concurrent clients: {num_clients}")
    print(f"  - Messages per client: {messages_per_client}")
    print(f"  - Total messages: {num_clients * messages_per_client}")
    print(f"{'='*60}\n")

    start_time = time.time()

    # Create concurrent client tasks
    tasks = [
        client_session(i, messages_per_client)
        for i in range(1, num_clients + 1)
    ]

    # Run all clients concurrently
    await asyncio.gather(*tasks)

    end_time = time.time()
    duration = end_time - start_time

    print(f"\n{'='*60}")
    print(f"Test completed!")
    print(f"  - Duration: {duration:.2f} seconds")
    print(f"  - Messages/second: {(num_clients * messages_per_client) / duration:.2f}")
    print(f"{'='*60}\n")


if __name__ == '__main__':
    print("WebSocket Server Load Tester")
    print("Make sure the server is running on ws://localhost:8765\n")

    # Run tests with increasing load
    asyncio.run(stress_test(num_clients=5, messages_per_client=3))

    print("\nRun with more clients:")
    print("  python test_concurrent.py")
    print("\nOr modify the script to test with:")
    print("  - asyncio.run(stress_test(num_clients=50, messages_per_client=10))")
    print("  - asyncio.run(stress_test(num_clients=100, messages_per_client=20))")
