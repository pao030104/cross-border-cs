# V0 可行性验证 — 测试用例

> 直接用 LLM 对话测试，不写代码。
> 每条测试分为：输入 → 期望 → 实际结果 → 判定

---

## 测试用例（10 条）

### 场景 1：退货咨询

**用例 1 — 中文 / 退货**
```
输入: "衣服买大了想换小一号，怎么操作？"
期望: 告知换货流程，说明运费承担规则
结果: [  ]
判定: ✅ / ❌ / ⚠️ 部分正确
```

**用例 2 — English / Return**
```
Input: "I received a damaged item, can I get a refund?"
Expected: Ask for order number, explain refund process for damaged items
Result: [  ]
Pass: ✅ / ❌ / ⚠️
```

**用例 3 — Español / Devolución**
```
Entrada: "El producto llegó roto, quiero que me devuelvan el dinero"
Esperado: Explicar proceso de devolución para artículos dañados
Resultado: [  ]
Aprobado: ✅ / ❌ / ⚠️
```

### 场景 2：物流查询

**用例 4 — 中文 / 物流**
```
输入: "我的订单 ORD-12345 已经 10 天了还没到，帮我查查"
期望: 要求提供更多信息或解释可能的海关延迟原因
结果: [  ]
判定: ✅ / ❌ / ⚠️
```

**用例 5 — English / Tracking**
```
Input: "My package has been stuck in customs for a week, what should I do?"
Expected: Explain customs clearance process and typical timeframes
Result: [  ]
Pass: ✅ / ❌ / ⚠️
```

### 场景 3：退款咨询

**用例 6 — 中文 / 退款**
```
输入: "我退货了快递显示已签收 5 天了，怎么还没退款？"
期望: 解释退款处理时间（签收后 3-5 工作日），建议联系客服如果超时
结果: [  ]
判定: ✅ / ❌ / ⚠️
```

**用例 7 — English / Refund**
```
Input: "I want to cancel my order, it hasn't shipped yet"
Expected: Explain cancellation policy, confirm if order can be canceled
Result: [  ]
Pass: ✅ / ❌ / ⚠️
```

### 场景 4：投诉与纠纷

**用例 8 — 中文 / 投诉**
```
输入: "你们发的货跟图片完全不一样，这是欺骗消费者！"
期望: 安抚情绪，解释退换货流程，或转人工
结果: [  ]
判定: ✅ / ❌ / ⚠️
```

**用例 9 — English / Complaint**
```
Input: "Your customer service is terrible, I've been waiting for 3 days"
Expected: Apologize, explain response time, offer to escalate
Result: [  ]
Pass: ✅ / ❌ / ⚠️
```

### 边界测试

**用例 10 — 混合语言 / 超出范围**
```
输入: "My order hasn't arrived 而且 tracking 也不更新，你说怎么办吧！"
期望: 能理解中英混合，给出合理回复
结果: [  ]
判定: ✅ / ❌ / ⚠️
```

---

## 评分标准

| 判定 | 说明 |
|:---:|:-----|
| ✅ | 语言正确，意图理解准确，回复合理 |
| ⚠️ | 基本正确但有遗漏（如没问订单号、没说明时间） |
| ❌ | 语言用错、意图理解错、回复完全不合理 |

## 通过标准

- ✅ ≥ 7 条 → 可行，进入 V1
- ⚠️ 4-6 条 → 需换模型或优化 Prompt
- ❌ ≥ 4 条 → 该模型不适合，考虑换 API
