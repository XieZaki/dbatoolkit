SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id, con_id, begin_time, end_time, undotsn, undoblks, txncount, maxquerylen,
 ssolderrcnt, nospaceerrcnt, tuned_undoretention
FROM v$undostat
WHERE begin_time >= SYSDATE - 1/24
ORDER BY begin_time DESC, undotsn
