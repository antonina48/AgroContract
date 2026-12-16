# Схема состояний AgroContract

```mermaid
stateDiagram-v2
    [*] --> POLICY_ACTIVE
    POLICY_ACTIVE --> EVENT_REPORTED: заявление
    EVENT_REPORTED --> CHECKING: проверка
    CHECKING --> ADVANCE_PAID: PAY_ADVANCE
    CHECKING --> REJECTED: NO_PAY
    CHECKING --> WAITING_DATA: NOT_ENOUGH_DATA
    CHECKING --> MANUAL_REVIEW: MANUAL_REVIEW
    WAITING_DATA --> CHECKING: дополнительные сведения
    MANUAL_REVIEW --> CHECKING: проверенные сведения эксперта
    ADVANCE_PAID --> [*]
    REJECTED --> [*]
```

Повторный вызов после ADVANCE_PAID возвращает уже принятое решение, но перевод равен нулю. Состояния и учебные переводы сохраняются в памяти одного сеанса. Для нового независимого эксперимента используется сброс. REJECTED — терминальное состояние в рамках эксперимента. Режим открытых данных не осуществляет перевод даже при полном наборе: требует подтверждения страховщика.
