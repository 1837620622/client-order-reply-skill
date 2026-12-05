#!/usr/bin/env python3
"""给客户的回复做 AI 味体检。
用法  python3 ai_lint.py "回复内容" [--client "客户这条"] [--prev "上一条"] [--prev "上上条"] [--save]\n      定稿发出后加 --save 记入历史，之后每次自动和最近 8 条比句首与开头
      echo 回复 | python3 ai_lint.py
只是提示，不是判决。报出来的地方自己读一遍再决定怎么改。"""
import re
import sys

args = sys.argv[1:]
client = ""
if "--client" in args:
    k = args.index("--client")
    if k + 1 < len(args):
        client = args[k + 1]
    del args[k:k + 2]
prev = []
while "--prev" in args:
    k = args.index("--prev")
    if k + 1 < len(args):
        prev.append(args[k + 1])
    del args[k:k + 2]
text = (" ".join(args) if args else sys.stdin.read()).strip()
prev = [p.strip() for p in prev if p.strip()]
# 历史自动比对（用户 2026-12-02 句式不能重复）：没传 --prev 也拿最近 8 条发过的回复比
import os
save = "--save" in args
if save:
    args.remove("--save")
    text = (" ".join(args) if args else sys.stdin.read()).strip()
HIST = os.path.expanduser(os.environ.get("COR_HIST", "~/.cache/client-order-reply/history.txt"))
hist = []
if os.path.exists(HIST):
    hist = [l.strip() for l in open(HIST, encoding="utf-8") if l.strip()][-8:]
if not prev:
    prev = hist[-3:]
hits = []


def flag(level, msg):
    hits.append((level, msg))


# 标点，只允许 ，。？ 和必要的数字字母（用户 2026-11-23）
# 放行 版本号小数点 15.1，数字后的 %，ASCII 术语内部的连字符和下划线 PSM-DID
def is_allowed(i, c):
    if c in "，。？" or c.isspace():
        return True
    if "\u4e00" <= c <= "\u9fff" or c.isascii() and c.isalnum():
        return True
    left = text[i - 1] if i > 0 else ""
    right = text[i + 1] if i + 1 < len(text) else ""
    if c == "." and left.isdigit() and right.isdigit():
        return True
    if c == "%" and left.isdigit():
        return True
    if c in "-_+" and left.isascii() and left.isalnum() and right.isascii() and right.isalnum():
        return True
    return False


bad = sorted({c for i, c in enumerate(text) if not is_allowed(i, c)})
if bad:
    flag("必改", "出现不该用的标点或符号 " + " ".join(bad) + "，只用 ，。？")
if re.search(r"\.(dta|xlsx|xls|csv|stp|step|pfd|slx|mdl|m|py|do|docx|pdf)(?![A-Za-z0-9])", text, re.I):
    flag("必改", "文件后缀带了点号，写成 dta文件 这种")

# 用词
words = {
    "必改": ["您", "亲", "宝", "老板", "家人们", "我们", "团队", "工作室", "同事", "为您", "感谢", "期待", "希望对你有帮助",
            "如有需要", "请注意", "提醒一下", "非常理解", "一站式", "量身定制", "性价比", "进行", "实现", "针对", "基于",
            "从而", "进而", "此外", "综上", "总的来说", "换句话说", "值得一提", "首先", "其次", "一方面",
            "不仅", "而是", "完全没问题", "绝对", "保证", "包过", "100%", "咋们", "你导", "心里有个数", "预算多少",
            "多少预算", "能接受多少", "你出多少", "思路很对", "想法很好", "问得好", "考虑得很周到", "很专业", "太对了",
            "说得对", "留v", "加微信", "加个微信", "微信细聊", "微信", "vx", "VX", "v信"],
    "留意": ["确实", "其实", "主要是", "关键是", "核心是", "本质上", "费用", "相应", "整体", "环节", "层面", "维度",
            "确保", "提供", "完成", "放心", "省心", "一步到位", "全方位", "高效", "优质", "尽力", "好好想想",
            "这样一来", "最晚什么时候", "所以", "因此", "以便", "相关"],
}
if re.search(r"(^|[，。？])(第一|第二|第三|最后)[，是]", text):
    flag("必改", "第一第二最后 这种列条结构，拆成自然的话")
for level, ws in words.items():
    got = [w for w in ws if w in text]
    if got:
        flag(level, "用词 " + " ".join(got))

if re.search(r"什么时候要([，。？]|$)", text):
    flag("留意", "什么时候要 是冷问，换成 方便的话跟我说下大概什么时候要用")

# 说话留余地（用户 2026-11-23）
hard = [w for w in ["我建议", "你应该", "一定要", "肯定是"] if w in text]
if hard:
    flag("留意", "说得太肯定 " + " ".join(hard) + "，换成 我觉得，要不，可以考虑，可能，一般，应该能")

# 开头
if re.match(r"^(图收到了|收到|好的|明白了|看了一下)", text):
    flag("必改", "开头是确认废话，第一句直接切重点（用户 2026-11-23）")
elif re.match(r"^(明白|当然|没关系，?.{0,6}确实|你好|您好)", text):
    flag("必改", "开头是客服式接话，从客户刚说的那句接，或者直接说判断")

openers = ["好的呢", "好嘞", "好的", "行呀", "可以的", "没问题呀", "没问题", "这个好办", "哈哈", "收到啦", "收到",
           "没事", "行", "可以"]


def opener(t):
    for o in openers:
        if t.startswith(o):
            return o
    return t[:3]


def particles(t):
    return frozenset(c for c in "呀呢哈嘞啦吧哦嘛" if c in t)


op, pt = opener(text), particles(text)
for p in prev:
    if opener(p) == op:
        flag("必改", f"开头 {op} 和前几条一样，换个开头或者直接从客户的话接")
        if particles(p) == pt:
            flag("留意", "语气没交叉，和前几条的语气词组合，句式开头都一样，按客户这条的情绪换成暖，热情或平实专业")
        break

# 祝福和内容重复
bless = ["一路发", "沾点喜气", "沾沾光", "沾点光", "顺顺利利", "图个吉利"]
for p in prev:
    same = [b for b in bless if b in p and b in text]
    if same:
        flag("必改", "祝福 " + " ".join(same) + " 前几条用过，换个说法或者这条不带")
    pc = re.sub(r"[，。？\s]", "", p)
    tc = re.sub(r"[，。？\s]", "", text)
    rep = {tc[i:i + 10] for i in range(len(tc) - 9) if tc[i:i + 10] in pc}
    if rep:
        flag("留意", "和前几条有整段重复 " + " ".join(sorted(rep)[:3]) + "，说过的不再说")

# 口头禅过密
for w, n in [("这块", 2), ("直接", 2), ("我这边", 1), ("你那边", 1), ("你这边", 1), ("咱们", 1), ("一下", 2),
             ("我会", 1), ("我可以", 1)]:
    c = text.count(w)
    if c > n:
        flag("留意", f"{w} 出现 {c} 次，最多 {n} 次")
c = sum(text.count(x) for x in "呀呢哈嘞")
if c > 2:
    flag("留意", f"语气词 呀呢哈嘞 共 {c} 个，一段最多2个")

# 不评判不指挥，不套万能收尾（用户 2026-11-24，外资私募单）
if re.search(r"你(现在)?(这么|这样|这个)(翻|做|弄|查|找|搞|路子|方法|思路).{0,8}(反而|才是|最|挺|更|很)(准|对|好|快|靠谱|稳)", text):
    flag("必改", "在给客户的做法打分，像领导批示，删掉，改成说自己知道或不知道的")
wan = [w for w in ["跟我说一声就行", "说一声就行", "跟我说一声", "随时找我", "随时问我", "随时来问", "有问题随时", "有需要随时", "随时联系"] if w in text]
# 用户 2026-11-28：带单时用软邀请，点名具体那件活再说随时找我，不直接报价
soft = re.search(r"(要是|如果|需要|想)[^。？]{0,24}(让我|我来|找我)[^。？]{0,12}(弄|做|改|跑|看|处理)?[^。？]{0,10}(的话)?[，]?随时(找我|联系)", text)
if wan and not soft:
    flag("必改", "万能收尾 " + " ".join(wan) + "，谁都能说等于没说，换成具体的事或我自己的动作，没有就答完停")
if re.search(r"你[^。？]{0,14}就行[。]?", text) or re.search(r"(^|[，。])你(先|直接)", text):
    flag("留意", "你…就行 你先 你直接 是给客户派活，像在安排人，改成我能做什么或者删掉")

# 开头口气词连用（用户 2026-11-24）
def kq(x):
    m=re.match(r"(哦哦|嗯嗯|噢这样|噢|哦|嗯|啊这个|啊|对|行)", x.strip()); return m.group(1) if m else ""
if prev and kq(text) and kq(text)==kq(prev[-1]):
    flag("留意", f"开头和上一条都用 {kq(text)}，换一个接话或者直接说事")

# 送客式结尾
if re.search(r"(你先考虑|想好了|定了随时|随时联系)", text[-30:]) and not soft:
    flag("留意", "结尾像送客，客户没说不做的话换成一句话能回的下一步")

# 排比和对称
if re.search(r"(，[^，。]{2,8}){3}，还有", text) or text.count("，还有") > 1:
    flag("留意", "三连并列，只挑最要紧的一两件说")
if re.search(r"(既|又|还能).{2,10}(又|还|也).{2,10}(还|也)", text):
    flag("留意", "既又还 排比")
if re.search(r"(小了|少了|多了).{0,4}(也|就).{0,6}(下来|上去|少|多)", text):
    flag("留意", "X了Y也Z 这种因果对称句，改成直说")
if text.count("？") > 1:
    flag("留意", "问号超过一个，一次只问一件")

# 豆包味（用户 2026-11-23，分支定界单）：罗列交付清单，替老师打包票，主动解释自己为什么多做
doubao = [w for w in ["老师一看", "一看就能", "一看就懂", "都写清楚", "写得清清楚楚", "明明白白", "顺手把", "能直接抄", "包你"] if w in text]
if re.search(r"不然.{0,15}(会乱|看不懂|对不上|没出处)", text):
    doubao.append("不然…会乱")
if doubao:
    flag("必改", "豆包味 " + " ".join(doubao) + "，删掉卖点和解释，只留判断和下一步")
for seg in re.split(r"[。？]", text):
    if seg.count("，") >= 5 and len(seg) > 45:
        flag("留意", "一句里逗号串太长，像在罗列交付清单：" + seg[:20] + "…，只留最要紧的一两样")
        break

# 大白话，不用俚语黑话；回质疑不先认可客户（用户 2026-12-04）
slang = [w for w in ["够硬", "很硬", "硬核", "硬气", "出处硬", "够顶", "拿捏", "稳稳的", "妥妥的"] if w in text]
if slang:
    flag("必改", "俚语或含糊说法 " + " ".join(slang) + "，换成大家都懂的具体意思，比如 在期刊目录里，期刊档次够")
if re.search(r"(顾虑|担心|疑问|问题)(是|很)(对|合理|有道理)的?", text):
    flag("必改", "先认可客户的顾虑是套话，改成 这个我考虑到了，再说刚做了什么，结果，接下来怎么弄")

# 逻辑一条线（用户 2026-11-24）：推论尾巴，讲自己打算怎么干
if re.search(r"(就|也就)(有数|清楚|明白|知道|心里有底)了", text):
    flag("必改", "推论尾巴 X就有数了 Y也就清楚了，听着通顺其实没说什么，换成具体的数或动作，或者删掉")
if re.search(r"我先(拿|用|把).{0,25}(比一比|看一看|试一试|对一对)", text):
    flag("留意", "在讲自己打算怎么干，先确认答了客户问的那件，方法是付费内容一句带过")

# 空目的句当理由（用户 2026-11-24）：理由要是具体动作
if re.search(r"帮你(配|选|定)(个|一个)?(最)?(合适|划算|适合)", text):
    flag("留意", "理由是空目的句 帮你配个最合适的，换成实打实的动作，比如 按预算适配工作量，或者删掉")

# 吉利尾数和吉利话（用户 2026-11-24）：平时报实在的数，拿不准才用
if re.search(r"\d*(888|666|88|66)(?!\d)", text) or any(b in text for b in bless):
    flag("留意", "用了吉利尾数或吉利话，平时按工作量报实在的数，只有价格实在拿不准才用，像销售就换掉")

# 问句位置随机（用户 2026-11-23）
def ends_with_q(t):
    last = [s for s in re.split(r"(?<=[。？])", t.strip()) if s.strip()]
    last = last[-1] if last else ""
    return "？" in last or bool(re.search(r"(吗|么|没有|呢)[。？]?$", last))


if prev and ends_with_q(text) and all(ends_with_q(p) for p in prev):
    flag("留意", "这条和前几条都以问句结尾，问句换到开头或中间，或者这条用一个动作收")

# 长短和前几条太接近（长短不固定，只比相对长短）
n = len(re.sub(r"\s", "", text))
pl = [len(re.sub(r"\s", "", p)) for p in prev]
if pl and all(abs(x - n) <= max(8, n * 0.2) for x in pl):
    flag("留意", "长短和前几条差不多，按客户这条问了什么定，长短自然交叉")

# 和客户这条比长短，像面对面说话（用户 2026-11-23）
if client.strip():
    cn = len(re.sub(r"\s", "", client))
    if n > max(30, cn * 4):
        flag("留意", f"客户这条 {cn} 字，回复 {n} 字，当面说会这么长吗，不是在讲价值或流程就删到只剩他要的那件")

# 太长（用户 2026-11-24）：极难问题一般50到100字左右
if n > 110:
    flag("留意", f"回复 {n} 字，极难问题一般50到100字就够，简单问题更短，不是用户点名要细说就删，或者拆两条")

# 不审批客户的想法（用户 2026-12-02，中财论文单）：客户提想法时逐条批 同意删 可以上 两头都说得通，像导师批作业
shen=[w for w in ["同意","赞同","认同","说得对","没错","有道理","说得通","说得过去","两头都","可以拿掉","可以上","可以保留","建议定成","建议改成","这个思路","你说的对","你的判断","思路是对的","思路没问题","方向没问题","方向是对的","没毛病","这个想法","你的想法","考虑得","挺合理","不太合理","站得住","站不住"] if w in text]
if shen:
    flag("必改", "在审批客户的想法 "+" ".join(shen)+"，不打分不表态，直接说接下来怎么弄，客户问的那件先答")
if len(re.findall(r"(那条|这条|那个|这个)[^。，]{0,4}(删|拿掉|去掉|保留|可以|不行|上)", text))>=2:
    flag("必改", "逐条点评客户的几条想法，像在回审稿意见，挑他真问的那件接着说，其余并成一句动作")
if re.search(r"一个是[^。]{1,20}一个是", text) or re.search(r"(它|那篇)(做|讲|说)的是[^。]{1,12}(这篇|我们|这边)(做|讲)的是", text):
    flag("留意", "一个是…一个是 它做的是…这篇做的是 对称句，书面腔，改成顺着说")
pz=[w for w in ["需要注意","值得注意","问题在于","关键在于","难点在于","在于","从理论上","从逻辑上","理论上来说","逻辑上","整体来说","整体来看","可以考虑","不妨","建议你","更合适","更为"] if w in text]
if pz:
    flag("留意", "旁观批注腔 "+" ".join(pz)+"，像在写审稿意见，换成自己当面怎么想的，谁怕什么于是怎么做")

# 习惯性反问收尾（用户 2026-12-02）
tail=re.split(r"(?<=[。？])", text.strip())
tail=[t for t in tail if t.strip()]
if tail and re.search(r"(你看呢|你觉得呢|要不要|可以吗|行吗|好吗|怎么样|如何|咋样|对吧|是吧|您看)[？。]?$", tail[-1].strip()):
    flag("必改", "结尾习惯性反问 "+tail[-1].strip()[-8:]+"，该答就答完，用答案或我自己的动作收，只有缺了没法做的那项才问")

# 第一句挂钩子（用户 2026-12-02）：带 --client 时，第一句要和客户最后一句有共同的词
if client.strip():
    def grams(t):
        t=re.sub(r"\s","",t)
        g=set(re.findall(r"[A-Za-z0-9]{2,}",t))
        han=re.sub(r"[^\u4e00-\u9fff]","",t)
        stop=set("我你他她的了是在有就也都这那个吗呢吧啊哈嗯不要还和与")
        for i in range(len(han)-1):
            b=han[i:i+2]
            if not (b[0] in stop and b[1] in stop):
                g.add(b)
        return g
    csents=[x for x in re.split(r"[。？！?!\n]", client) if x.strip()]
    rsents=[x for x in re.split(r"[。？]", text) if x.strip()]
    if csents and rsents and len(client)>12:
        r0=rsents[0].strip(); ctail="".join(csents[-2:])
        stopc=set("我你他她的了是在有就也都这那个吗呢吧啊哈嗯不要还和与一")
        shared=set(c for c in r0 if "\u4e00"<=c<="\u9fff" and c not in stopc) & set(ctail)
        if not re.match(r"^(那|这|对|嗯|哦|噢|行|啊)", r0) and not (grams(r0) & grams(ctail)) and len(shared)<2:
            flag("留意", "第一句没挂上客户最后说的那件，客户的疑问，担心，数字或名词拿一个过来接")
if re.match(r"^(关于|针对)?你(刚才|刚刚)?(提到|说|讲)的", text.strip()) or text.strip().startswith("关于"):
    flag("必改", "开头在复述客户的话，关于你提到的 你说的这个，直接说那件事本身")
if text.count("。")+text.count("？")>=3 and len(re.findall(r"(还有|另外|再一个|再就是)", text))>=2:
    flag("留意", "一条里回了三件以上，只挑他问的和他担心的那一两件，其余拆条或删")

if any(w in text for w in ["微信","vx","VX","v信"]):
    flag("必改", "提到微信写成 绿泡泡（用户 2026-12-02）")

# 人设 万能接单员（用户 2026-12-02）
ruo=[w for w in ["我不会","不太会","没做过","不太懂","我不懂","做不了","不擅长","不太熟","没接触过"] if w in text]
if ruo:
    flag("留意", "人设是啥单都接得住 "+" ".join(ruo)+"，不熟的先查透，拿不准说成 我看下文件 我查一下，真做不了交给用户定")

# 卑微改口（用户 2026-12-02）
bw=[w for w in ["回头想了","回头看了","仔细想了想","想了一下","想了下","刚才说的不对","之前没考虑","没考虑到","是我疏忽","我的问题","说得在理","被你一说","你提醒得对","抱歉","不好意思"] if w in text]
if bw:
    flag("必改", "卑微或暴露改口 "+" ".join(bw)+"，直接用 我这边用… 说新方案和理由，不认错不复盘")

# 句首框架重复（用户 2026-12-02）：一条里句首撞，和最近发过的句首撞，都像机器
def heads(t):
    return [x[:3] for x in re.split(r"[。？]", t) if len(x) >= 3]
hd = heads(text)
dup_in = sorted({h for h in hd if hd.count(h) > 1})
if dup_in:
    flag("留意", "这一条里几句的开头一样 " + " ".join(dup_in) + "，换掉一个")
old = set()
for p in prev + hist:
    old.update(heads(p))
dup_old = [h for h in dict.fromkeys(hd[1:]) if h in old and h != hd[0]]
if hd and hd[0] in old:
    flag("必改", "第一句开头 " + hd[0] + " 最近几条用过，开头别固定成一个万能句")
if dup_old:
    flag("留意", "句首 " + " ".join(dup_old) + " 最近几条也这么起句，是专有名词就放过，是套路句就换")

if not hits:
    print("没查出明显 AI 味。机器查不出语气，最后自己念一遍，像不像本人在手机上打的。")
for level, msg in hits:
    print(f"[{level}] {msg}")
if save:
    os.makedirs(os.path.dirname(HIST), exist_ok=True)
    with open(HIST, "a", encoding="utf-8") as f:
        f.write(text.replace("\n", " ") + "\n")
    print("已记入历史，下次自动比对")
