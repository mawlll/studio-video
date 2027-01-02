"""Il pezzo dello schema GraphQL di Buffer che usa app/tiktok.py, copiato dal riferimento pubblico (developers.buffer.com, 31/12/2026), e chi controlla le richieste come farebbe Buffer:
nomi, tipi, argomenti, enum, campi obbligatori. `esegui` risponde solo i campi chiesti. Se tiktok.py chiede un campo nuovo, va aggiunto qui GUARDANDO il riferimento, non copiandolo dal programma."""
import re
from datetime import datetime

SCALARI = {"Float": float, "ID": str, "String": str, "Boolean": bool, "Int": int, "DateTime": str, "AssetId": str, "ChannelId": str, "OrganizationId": str, "PostId": str}
ENUM = {"ChannelType": {"account", "business", "channel", "group", "page", "profile"}, "PostType": {"carousel", "event", "ghost_post", "offer", "post", "reel", "regularVideo", "short", "story", "thread"},
        "SchedulingType": {"automatic", "notification"}, "ShareMode": {"addToQueue", "customScheduled", "shareNext", "shareNow"}, "PostSortableKey": {"dueAt", "createdAt"}, "SortDirection": {"asc", "desc"},
        "PostStatus": {"draft", "error", "needs_approval", "scheduled", "sending", "sent"}, "NotificationStatus": {"markedAsPublished", "notified"}, "AssetType": {"document", "image", "video"},
        "AssetStatus": {"failed", "processing", "ready"}, "PostMetricUnit": {"count", "percentage"},
        # developers.buffer.com, 01/01/2027: PostMetricType, coi valori elencati nella descrizione
        "PostMetricType": {"reactions", "comments", "shares", "reposts", "reach", "impressions", "views", "clicks", "engagementRate", "saves", "follows", "quotes", "viewers", "totalTimeWatched",
                           "averageTimeWatched", "likes", "freeSubscriptions", "paidSubscriptions", "postCount"},
        "Service": {"bluesky", "facebook", "googlebusiness", "instagram", "linkedin", "mastodon", "pinterest", "startPage", "substack", "threads", "tiktok", "twitter", "whatsapp", "youtube"}}
# campo: tipo, oppure (tipo, argomenti)
TIPI = {
    "Query": {"account": "Account!", "channels": ("[Channel!]!", {"input": "ChannelsInput!"}), "dailyPostingLimits": ("[DailyPostingLimitStatus!]!", {"input": "DailyPostingLimitsInput!"}),
              "post": ("Post!", {"input": "PostInput!"}), "posts": ("PostsResults!", {"after": "String", "first": "Int", "input": "PostsInput!"})},
    "Mutation": {"createPost": ("PostActionPayload!", {"input": "CreatePostInput!"}), "deletePost": ("DeletePostPayload!", {"input": "DeletePostInput!"})},
    "Account": {"id": "ID!", "name": "String", "organizations": "[Organization!]!"},
    "Organization": {"id": "OrganizationId!", "name": "String!"},
    "Channel": {"id": "ChannelId!", "name": "String!", "displayName": "String", "service": "Service!", "type": "ChannelType!", "isDisconnected": "Boolean!", "isLocked": "Boolean!", "isQueuePaused": "Boolean!", "metadata": "ChannelMetadata"},
    "TiktokMetadata": {"defaultToReminders": "Boolean!"}, "InstagramMetadata": {"defaultToReminders": "Boolean!"},
    "DailyPostingLimitStatus": {"channelId": "ChannelId!", "isAtLimit": "Boolean!", "limit": "Int", "scheduled": "Int!", "sent": "Int!"},
    "Post": {"id": "PostId!", "status": "PostStatus!", "schedulingType": "SchedulingType", "notificationStatus": "NotificationStatus", "dueAt": "DateTime", "sentAt": "DateTime", "createdAt": "DateTime!", "text": "String!",
             "shareMode": "ShareMode!", "channelId": "ChannelId!", "externalLink": "String", "error": "PostPublishingError", "assets": "[Asset!]!",
             "metrics": "[PostMetric!]", "metricsUpdatedAt": "DateTime"},
    "PostMetric": {"type": "PostMetricType!", "name": "String!", "description": "String!", "value": "Float!", "unit": "PostMetricUnit!"},
    "PostPublishingError": {"message": "String!", "rawError": "String", "supportUrl": "String"},
    "VideoAsset": {"id": "ID", "type": "AssetType!", "status": "AssetStatus!"},
    "PostsResults": {"edges": "[PostsEdge!]", "pageInfo": "PaginationPageInfo!"},
    "PostsEdge": {"cursor": "String!", "node": "Post!"},
    "PaginationPageInfo": {"endCursor": "String", "hasNextPage": "Boolean!", "hasPreviousPage": "Boolean!", "startCursor": "String"},
    "PostActionSuccess": {"post": "Post!"}, "DeletePostSuccess": {"id": "PostId!"},
    **{x: {"message": "String!"} for x in ("NotFoundError", "UnauthorizedError", "UnexpectedError", "RestProxyError", "LimitReachedError", "InvalidInputError", "VoidMutationError")}}
INTERFACCE = {"MutationError": {"message": "String!"}, "Asset": {"id": "ID", "type": "AssetType!", "status": "AssetStatus!"}}
SOTTO = {"MutationError": {"NotFoundError", "UnauthorizedError", "UnexpectedError", "RestProxyError", "LimitReachedError", "InvalidInputError", "VoidMutationError"}, "Asset": {"VideoAsset"},
         "ChannelMetadata": {"TiktokMetadata", "InstagramMetadata"}, "DeletePostPayload": {"DeletePostSuccess", "VoidMutationError"},
         "PostActionPayload": {"PostActionSuccess", "NotFoundError", "UnauthorizedError", "UnexpectedError", "RestProxyError", "LimitReachedError", "InvalidInputError"}}
INGRESSO = {
    "ChannelsInput": {"organizationId": "OrganizationId!"}, "PostInput": {"id": "PostId!"}, "DeletePostInput": {"id": "PostId!"},
    "DailyPostingLimitsInput": {"channelIds": "[ChannelId!]!", "date": "DateTime"},
    "PostsInput": {"filter": "PostsFiltersInput", "organizationId": "OrganizationId!", "sort": "[PostSortInput!]"},
    "PostsFiltersInput": {"channelIds": "[ChannelId!]", "createdAt": "DateTimeComparator", "dueAt": "DateTimeComparator", "status": "[PostStatus!]"},
    "DateTimeComparator": {"start": "DateTime", "end": "DateTime"}, "PostSortInput": {"field": "PostSortableKey!", "direction": "SortDirection!"},
    "CreatePostInput": {"assets": "[AssetInput!]", "channelId": "ChannelId!", "dueAt": "DateTime", "metadata": "PostInputMetaData", "mode": "ShareMode!", "saveToDraft": "Boolean", "schedulingType": "SchedulingType!", "text": "String"},
    "AssetInput": {"video": "VideoAssetInput"}, "VideoAssetInput": {"id": "AssetId", "metadata": "VideoMetadataInput", "url": "String"}, "VideoMetadataInput": {"thumbnailOffset": "Int", "title": "String"},
    "PostInputMetaData": {"tiktok": "TikTokPostMetadataInput", "instagram": "InstagramPostMetadataInput"},
    # developers.buffer.com, 01/01/2027: type e shouldShareToFeed obbligatori per Instagram
    "InstagramPostMetadataInput": {"type": "PostType!", "shouldShareToFeed": "Boolean!", "isAiGenerated": "Boolean", "firstComment": "String"}, "TikTokPostMetadataInput": {"isAiGenerated": "Boolean", "isBrandedContent": "Boolean", "isBrandOrganic": "Boolean", "title": "String"}}


class Sbagliata(Exception):
    """Buffer direbbe GRAPHQL_VALIDATION_FAILED."""


def no(x):
    raise Sbagliata(x)


class Lettore:
    def __init__(s, testo):
        s.t = re.findall(r'"[^"]*"|\.\.\.|[A-Za-z_]\w*|-?\d+|[^\s,]', testo) + [""]
        s.i = 0

    def c(s, atteso=None):
        x = s.t[s.i]; s.i += 1
        if atteso is not None and x != atteso:
            no(f"atteso «{atteso}», trovato «{x}»")
        return x

    def se(s, x):
        if s.t[s.i] == x:
            s.i += 1
            return True

    def nome(s):
        x = s.c()
        return x if re.fullmatch(r"[A-Za-z_]\w*", x) else no(f"nome atteso, trovato «{x}»")

    def tipo(s):
        x = f"[{s.tipo()}{s.c(']')}" if s.se("[") else s.nome()
        return x + "!" if s.se("!") else x

    def valore(s):
        if s.se("$"):
            return ("var", s.nome())
        if s.se("{"):
            r = {}
            while not s.se("}"):
                k = s.nome(); s.c(":"); r[k] = s.valore()
            return ("oggetto", r)
        if s.se("["):
            r = []
            while not s.se("]"):
                r.append(s.valore())
            return ("lista", r)
        x = s.c()
        return ("dato", x[1:-1] if x[:1] == '"' else int(x) if re.fullmatch(r"-?\d+", x) else {"true": True, "false": False, "null": None}[x] if x in ("true", "false", "null") else ("enum", x))

    def scelte(s):
        """[(campo, argomenti, scelte)] e [("...", tipo, scelte)]"""
        r = []; s.c("{")
        while not s.se("}"):
            if s.se("..."):
                s.c("on"); r.append(("...", s.nome(), s.scelte())); continue
            n, a = s.nome(), {}
            if s.se("("):
                while not s.se(")"):
                    k = s.nome(); s.c(":"); a[k] = s.valore()
            r.append((n, a, s.scelte() if s.t[s.i] == "{" else None))
        return r or no("nessun campo chiesto")

    def tutto(s):
        op, dich = s.c() if s.t[s.i] in ("query", "mutation") else "query", {}
        if s.t[s.i] not in ("(", "{"):
            s.nome()
        if s.se("("):
            while not s.se(")"):
                s.c("$"); k = s.nome(); s.c(":"); dich[k] = s.tipo()
        r = s.scelte(); s.c("")
        return op, dich, r


def nudo(t):
    return t.strip("[]!")


def entra(t, v, dove):
    """Un valore vero (json) contro un tipo d'ingresso."""
    if t.endswith("!"):
        return no(f"{dove}: obbligatorio") if v is None else entra(t[:-1], v, dove)
    if v is None:
        return
    if t[0] == "[":
        for x in v if isinstance(v, list) else [v]:
            entra(t[1:-1], x, dove)
    elif t in ENUM:
        isinstance(v, str) and v in ENUM[t] or no(f"{dove}: {v!r} non e' un {t}")
    elif t in SCALARI:
        type(v) is SCALARI[t] or no(f"{dove}: {v!r} non e' {t}")
        if t == "DateTime":
            try:
                datetime.fromisoformat(v.replace("Z", "+00:00")).tzinfo or no(f"{dove}: data senza fuso")
            except ValueError:
                no(f"{dove}: data {v!r}")
    elif t in INGRESSO:
        isinstance(v, dict) or no(f"{dove}: serve un {t}")
        for k in v:
            k in INGRESSO[t] or no(f"{dove}: {t} non ha «{k}»")
        for k, x in INGRESSO[t].items():
            entra(x, v.get(k), f"{dove}.{k}")
        t == "AssetInput" and len([x for x in v.values() if x is not None]) != 1 and no(f"{dove}: un solo tipo di file")
    else:
        no(f"{dove}: tipo {t} sconosciuto")


def svolgi(v, t, dich, variabili, dove):
    """Dal testo al valore json, coi tipi delle variabili controllati."""
    come, x = v
    if come == "var":
        x in dich or no(f"{dove}: ${x} non dichiarata")
        dich[x].rstrip("!") == t.rstrip("!") and (dich[x].endswith("!") or not t.endswith("!")) or no(f"{dove}: ${x} e' {dich[x]}, serve {t}")
        return variabili.get(x)
    if come == "oggetto":
        campi = INGRESSO.get(nudo(t)) or no(f"{dove}: {t} non e' un oggetto")
        return {k: svolgi(y, campi.get(k) or no(f"{dove}: {nudo(t)} non ha «{k}»"), dich, variabili, f"{dove}.{k}") for k, y in x.items()}
    if come == "lista":
        return [svolgi(y, t.rstrip("!")[1:-1], dich, variabili, dove) for y in x]
    if isinstance(x, tuple):
        return x[1] if nudo(t) in ENUM else no(f"{dove}: «{x[1]}» senza virgolette")
    return no(f"{dove}: enum fra virgolette") if isinstance(x, str) and nudo(t) in ENUM else x


def controlla(t, scelte, dove):
    """Ogni campo chiesto esiste, e gli oggetti hanno i loro sottocampi."""
    t = nudo(t); campi = TIPI.get(t) or INTERFACCE.get(t) or {}
    if not campi and t not in SOTTO:
        return no(f"{dove}: {t} non ha sottocampi") if scelte else None
    for n, a, sotto in scelte or no(f"{dove}: servono i sottocampi di {t}"):
        if n == "...":
            a in TIPI or a in SOTTO or no(f"{dove}: tipo «{a}» sconosciuto")
            (SOTTO.get(a) or {a}) & (SOTTO.get(t) or {t}) or no(f"{dove}: {a} non puo' stare in {t}")
            controlla(a, sotto, f"{dove}<{a}>")
        elif n != "__typename":
            c = campi.get(n) or no(f"{dove}: {t} non ha il campo «{n}»")
            c = c if isinstance(c, tuple) else (c, {})
            for k in a:
                k in c[1] or no(f"{dove}.{n}: argomento «{k}» sconosciuto")
            controlla(c[0], sotto, f"{dove}.{n}")


def esce(t, v, scelte, dove):
    """Solo i campi chiesti. AssertionError: e' il finto a non rispettare lo schema, non il programma."""
    if v is None:
        assert not t.endswith("!"), f"finto: {dove} non puo' mancare"
        return None
    t = t.rstrip("!")
    if t[0] == "[":
        return [esce(t[1:-1], x, scelte, dove) for x in v]
    if t in ENUM:
        assert v in ENUM[t], f"finto: {dove} {v!r}"
        return v
    if t in SCALARI:
        assert type(v) is SCALARI[t], f"finto: {dove} {v!r}"
        return v
    vero = v.get("__typename") or (t if t in TIPI else next(iter(SOTTO[t])) if len(SOTTO[t]) == 1 else None)
    assert vero in TIPI and vero in (SOTTO.get(t) or {t}), f"finto: {dove} e' {vero}, serve {t}"
    r = {}
    for n, a, sotto in scelte:
        if n == "...":
            if vero in (SOTTO.get(a) or {a}):
                r |= esce(vero, v, sotto, dove)
        elif n == "__typename":
            r[n] = vero
        else:
            c = TIPI[vero][n]
            r[n] = esce(c if isinstance(c, str) else c[0], v.get(n), sotto, f"{dove}.{n}")
    return r


def leggi(domanda, variabili):
    """(radice, argomenti gia' sciolti, come rispondere). Sbagliata se Buffer la rifiuterebbe."""
    op, dich, scelte = Lettore(domanda).tutto()
    t = "Query" if op == "query" else "Mutation"
    controlla(t, scelte, op)
    for k in variabili:
        k in dich or no(f"variabile «{k}» non dichiarata")
    for k, x in dich.items():
        nudo(x) in INGRESSO or nudo(x) in SCALARI or nudo(x) in ENUM or no(f"tipo «{x}» sconosciuto")
        entra(x, variabili.get(k), "$" + k)
    len(scelte) == 1 or no("una radice per volta, qui")
    n, a, sotto = scelte[0]
    c = TIPI[t][n]
    c = c if isinstance(c, tuple) else (c, {})
    args = {k: svolgi(v, c[1][k], dich, variabili, f"{n}({k})") for k, v in a.items()}
    for k, x in c[1].items():
        entra(x, args.get(k), f"{n}({k})")
    if args.get("first") is not None and not 1 <= args["first"] <= 100:
        no("first: da 1 a 100")
    return n, args, lambda v: esce(c[0], v, sotto, n)
