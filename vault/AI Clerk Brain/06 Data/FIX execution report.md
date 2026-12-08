---
tags:
  - data
---
How a broker tells us a trade was done. It is one line of tag=value pairs. A real message separates the pairs with an invisible character, shown here as a bar.

Every value below is made up. The message was checked against the FIX 4.4 dictionary.

```text
8=FIX.4.4|9=261|35=8|49=BROKERX|56=OURFIRM|34=215|52=20261112-14:03:22.118|37=ORD48213|11=CL4821|17=EX990114|150=F|39=2|1=ACC0042|55=EXMP|48=GB00EXAMPLE2|22=4|54=1|38=5000|32=5000|31=431.20|151=0|14=5000|6=431.20|15=GBX|60=20261112-14:03:22.101|75=20261112|64=20261116|30=XLON|10=073|
```

- **35=8**: an execution report
- **150=F and 39=2**: a trade, and the order is fully filled
- **54=1**: a buy
- **32 and 31**: quantity and price of this fill, 5,000 at 431.20
- **15=GBX**: the price is in pence
- **48 and 22=4**: the instrument, as an ISIN (a made-up one)
- **60**: the time of the trade, in UTC
- **75 and 64**: trade date and settlement date, two working days apart
- **30=XLON**: it traded on the London Stock Exchange
- **17**: the broker's own id for this fill

The pence trap sits in tag 15 ([[Known traps]]). The trade itself is fine: 5,000 × 431.20p = £21,560.00.

Up: [[File formats]].
