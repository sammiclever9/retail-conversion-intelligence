# Five-minute discussion: who would buy anyway?

1. Open the studio with no filters changed. A random test session purchased about 21% of the time; among flagged sessions about 37% purchased. Why do both percentages use the same outcome but different denominators?
2. Keep the October cutoff. Compare November and December precision, then note each month's background purchase rate. What changed even though the cutoff stayed the same?
3. Move the cutoff to 1.00. Why does the display say precision is *not defined*, while recall is 0%? Now set it to 0: every purchaser is found, but every session must be reviewed.
4. Suppose the business offers a discount to flagged customers. Is the observed purchase rate the incremental return of that discount?

**Worked answer.** Precision divides flagged purchasers by all flagged sessions; background conversion divides all purchasers by all sessions. With the same cutoff November had 283 purchasers among 673 flags; December had 74 among 294. Their background conversion rates were also very different. At a cutoff of 1 no session is flagged, so precision would divide by zero. A ranking score does not reveal who would buy *because of a discount*. A randomized offer vs no-offer comparison, with exposure measured before purchase and margin as an outcome, would address a different question. The historical features here are session-end summaries and cannot be reused for that live decision without an as-of feature rebuild.
