"""Baidu device authorization and verified, non-overwriting uploads."""
import hashlib
import json
import os
import re
import time
from threading import Lock
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field, SecretStr

OAUTH = "https://openapi.baidu.com/oauth/2.0/"
FILE = "https://pan.baidu.com/rest/2.0/xpan/file"
LOCATE = "https://d.pcs.baidu.com/rest/2.0/pcs/file"
BLOCK = 4 * 1024 * 1024
pending = {}
auth_lock = Lock()


class Credentials(BaseModel):
    app: str = Field(min_length=1, max_length=80, pattern=r'^[\w -]+$')
    key: str = Field(min_length=1, max_length=200)
    secret: SecretStr = Field(min_length=1, max_length=200)


def protect(data, decrypt=False):
    """Bind local credentials to the current Windows profile."""
    if os.name != "nt":
        return data
    import ctypes as c

    class Blob(c.Structure):
        _fields_ = [("length", c.c_uint32), ("data", c.c_void_p)]

    buf = c.create_string_buffer(data)
    src = Blob(len(data), c.addressof(buf))
    out = Blob()
    lib = c.windll.crypt32
    fn = lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    if not fn(c.byref(src), None, None, None, None, 1, c.byref(out)):
        raise HTTPException(409, "无法访问当前 Windows 用户的加密数据。")
    try:
        return c.string_at(out.data, out.length)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(out.data))


def client():
    return httpx.Client(timeout=60, headers={"User-Agent": "pan.baidu.com"})


def call(http, url, params, **kwargs):
    try:
        resp = http.request("POST" if kwargs else "GET", url, params=params, **kwargs)
        result = resp.json()
        if not isinstance(result, dict):
            raise ValueError
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "百度网盘连接失败或返回异常，请检查网络后重试。") from None
    error = result.get("error") or result.get("errno") or result.get("error_code")
    if error in ("authorization_pending", "slow_down"):
        raise HTTPException(409, "百度还未确认授权，请完成授权后稍等几秒再试。")
    if error or not resp.is_success:
        reason = {
            "invalid_client": "请核对 AppKey 和 SecretKey",
            "expired_token": "授权码过期，请重新授权",
            "access_denied": "授权已取消",
            "-7": "请核对应用目录名与上传权限",
            "-10": "网盘容量不足",
            "31024": "请先开通上传权限",
            "110": "请重新授权", "111": "授权过期，请重新授权",
        }.get(str(error), "请检查授权、应用目录和接口权限")
        code = str(error) if str(error).lstrip("-").isdigit() else str(resp.status_code)
        raise HTTPException(502, f"百度网盘请求失败（{code}），{reason}。")
    return result


def start(cfg):
    with client() as http:
        data = call(http, OAUTH + "device/code", dict(
            response_type="device_code", client_id=cfg.key, scope="basic,netdisk"))
    if not data.get("device_code") or not data.get("user_code"):
        raise HTTPException(502, "没有收到百度授权码。")
    with auth_lock:
        pending.clear()
        pending.update(cfg=cfg, code=data["device_code"], user=data["user_code"],
                       expires=time.time() + int(data.get("expires_in", 300)),
                       interval=max(5, int(data.get("interval", 5))), next=0)
    return {"code": data["user_code"]}


def finish(code):
    with auth_lock:
        if pending.get("user") != code or pending["expires"] <= time.time():
            raise HTTPException(409, "授权码已失效，请重新获取。")
        if time.time() < pending["next"]:
            raise HTTPException(409, "请稍等几秒再确认授权。")
        pending["next"] = time.time() + pending["interval"]
        cfg = pending["cfg"]
        with client() as http:
            data = call(http, OAUTH + "token", dict(
                grant_type="device_token", code=pending["code"], client_id=cfg.key,
                client_secret=cfg.secret.get_secret_value()))
        if not data.get("access_token") or not data.get("expires_in"):
            raise HTTPException(502, "未取得网盘授权，请重新连接。")
        pending.clear()
        return dict(app=cfg.app, token=data["access_token"],
                    expires=int(time.time()) + int(data["expires_in"]))


def upload_host(info):
    candidates = [info.get("host")] + [s.get("server") for s in info.get("servers", [])]
    for candidate in candidates:
        if candidate:
            host = urlsplit(candidate if "://" in candidate else "//" + candidate).hostname
            if host and re.fullmatch(r"[a-z0-9.-]+\.(baidu\.com|baidupcs\.com)", host):
                return "https://" + host
    raise HTTPException(502, "未获取到可用的百度上传地址。")


def upload(http, token, path, data):
    blocks = [memoryview(data)[i:i + BLOCK] for i in range(0, len(data), BLOCK)]
    hashes = [hashlib.md5(block).hexdigest() for block in blocks]
    form = dict(path=path, size=len(data), isdir=0, rtype=1, block_list=json.dumps(hashes))
    task = call(http, FILE, dict(method="precreate", access_token=token),
                data=dict(form, autoinit=1))
    if not task.get("uploadid") or not isinstance(task.get("block_list"), list):
        raise HTTPException(502, "预上传未返回有效任务，请重试。")
    common = dict(access_token=token, path=path, uploadid=task["uploadid"])
    if task["block_list"]:
        host = upload_host(call(http, LOCATE, dict(common, method="locateupload",
                                                  appid=250528, upload_version="2.0")))
        for i in task["block_list"]:
            if type(i) is not int or not 0 <= i < len(blocks):
                raise HTTPException(502, "网盘分片序号不正确。")
            part = call(http, host + "/rest/2.0/pcs/superfile2",
                        dict(common, method="upload", type="tmpfile", partseq=i),
                        files={"file": ("part", blocks[i].tobytes())})
            if part.get("md5") != hashes[i]:
                raise HTTPException(502, "文件分片校验失败，请重试。")
    item = call(http, FILE, dict(method="create", access_token=token),
                data=dict(form, uploadid=task["uploadid"]))
    if item.get("size") != len(data) or item.get("path") != path or not item.get("fs_id"):
        raise HTTPException(502, "云端文件信息与预期不符，请在网盘检查。")
    return dict(id=str(item["fs_id"]), path=path, size=len(data))
