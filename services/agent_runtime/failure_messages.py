"""Safe actionable messages for known provider failures; no private output."""


def failure_message(code, fallback):
    return {
        'DSH_PROVIDER_TRANSPORT_ERROR': '模型服务连接异常，本次没有得到完整结果；可稍后重新发起，已有内容和材料保留。',
        'DSH_PROVIDER_BALANCE_INSUFFICIENT': '模型服务余额不足或配额已耗尽（HTTP 402/403），本次未生成内容；请补充模型账户余额或配额后重新发起，已有内容和材料保留。',
        'DSH_LOCAL_PROXY_AUTH_FAILED': '本地模型代理鉴权失败（HTTP 403），请求未到达上游模型；请检查服务端代理配置后重试，已有内容和材料保留。',
        'DSH_PROVIDER_AUTH_FAILED': '模型服务认证失败，请检查服务端模型配置；已有内容和材料保留。',
        'DSH_PROVIDER_RATE_LIMITED': '模型服务请求过于频繁，请稍后重新发起；本次未自动重试，已有内容保留。',
        'DSH_PROVIDER_SERVER_ERROR': '模型服务暂时返回错误（HTTP 5xx），请稍后重新发起；已有内容和材料保留。',
        'DSH_OUTPUT_TRUNCATED': '模型输出达到长度上限，本次结果未应用；已有内容保留。',
    }.get(code, fallback)
