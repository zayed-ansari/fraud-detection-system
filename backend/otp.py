import os 
import hmac
import hashlib
import secrets
import redis 

redis_client = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    decode_responses=True
)

OTP_TTL =  300
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = 30
MAX_REQUESTS = 3


class OTPError(Exception):
    pass

def otp_key(account_id, txn_id):
    return f"portal:otp:{account_id}:{txn_id}"


def hash_otp(account_id, txn_id, outcome, code):
    secret = os.environ["SECRET_KEY"]

    message = f"{account_id}:{txn_id}:{outcome}:{code}"

    return hmac.new(
        secret.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()


def issue_otp(account_id, txn_id, outcome, remaining):
    ttl = min(OTP_TTL, int(remaining))

    if ttl <= 0:
        raise OTPError("Transaction has expired.")

    key = otp_key(account_id, txn_id)

    allowed = redis_client.set(
        f"{key}:cooldown",
        "1",
        nx=True,
        ex=min(RESEND_COOLDOWN, ttl)
    )

    if not allowed:
        raise OTPError("Please wait before requesting another OTP.")

    with redis_client.pipeline() as pipe:
        pipe.incr(f"{key}:requests")
        pipe.expire(f"{key}:requests", int(remaining), nx=True)
        requests, _ = pipe.execute()

    if requests > MAX_REQUESTS:
        raise OTPError("OTP request limit exceeded.")

    code = f"{secrets.randbelow(1_000_000):06d}"

    digest = hash_otp(account_id, txn_id, outcome, code)

    with redis_client.pipeline() as pipe:
        pipe.hset(key, mapping={
            "digest": digest,
            "outcome": outcome,
            "attempts": 0
        })

        pipe.expire(key, ttl)
        pipe.execute()

    return code, ttl


def verify_otp(account_id, txn_id, outcome, code):
    key = otp_key(account_id, txn_id)

    digest = hash_otp(account_id, txn_id, outcome, code)

    script = """
    local stored = redis.call('HGET', KEYS[1], 'digest')

    if not stored then
        return 0
    end

    local attempts = redis.call(
        'HINCRBY', KEYS[1], 'attempts', 1
    )

    local outcome = redis.call(
        'HGET', KEYS[1], 'outcome'
    )

    if stored == ARGV[1] and outcome == ARGV[2] then
        redis.call('DEL', KEYS[1])
        return 1
    end

    if attempts >= tonumber(ARGV[3]) then
        redis.call('DEL', KEYS[1])
    end

    return 0
    """

    result = redis_client.eval(
        script,
        1,
        key,
        digest,
        outcome,
        MAX_ATTEMPTS
    )

    return result == 1