import asyncio
import threading
import uuid

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
import redis
import etcd3
import time
import os
from lib.test import TestClass

app = FastAPI()

id = str(uuid.uuid4())


def get_redis():
    return redis.Redis(host='redis', port=6379, db=0, decode_responses=True)


def get_etcd():
    return etcd3.client(
        host=os.environ.get('ETCD_HOST', 'localhost'),
        port=int(os.environ.get('ETCD_PORT', 2379)),
    )


@app.on_event("startup")
async def register_service():
    client = get_etcd()
    lease = client.lease(ttl=10000000)
    client.put('/services', 'localhost:8000', lease)

    thread = threading.Thread(target=check_leader_reassign)
    thread.start()


def check_leader_reassign():
    redis = get_redis()
    leader_set = False

    print('checking')
    while True:
        print('checking')
        if redis.exists('leader1'):
            leader_set = True
        if redis.exists('leader1') or (not redis.exists('leader1') and leader_set):
            leader_set = True
            print("checking")
            leader = id if not redis.exists('leader1') else redis.get('leader1')
            followers = id if not redis.exists('followers') else redis.get('followers')
            print(f"leader {leader}")
            print(f'followers: {followers}')
            if leader == id or leader == '':
                redis.setex('leader1', 1, id)
        time.sleep(.5)

    


@app.get("/hello")
async def read_root(cache=Depends(get_redis)):
    redis = get_redis()

    leader = id if not redis.exists('leader1') else redis.get('leader1')
    followers = id if not redis.exists('followers') else await redis.get('followers')

    if (leader == id):
        redis.setex('leader1', 1, id)
        # TODO remove from followers
        return { "res": "I am the leader" }
    else:
        if id in followers.split(','):
            redis.set('followers', followers)
            return { "res": "I am a follower" }
        else:
            followersL = followers.split(',')
            followersL.append(id)
            newFoll = ''.join(followersL)
            redis.set('followers', newFoll)
