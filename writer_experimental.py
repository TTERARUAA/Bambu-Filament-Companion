"""Experimental transaction core. Not connected to the read-only application."""
import math
import observer as o

class ReconciliationRequired(Exception): pass

def submit(db, job_id, spool_id, expected_weight, grams, read_weight, write_weight):
    """Write once; an interrupted/ambiguous attempt remains blocked for review.

    This cannot make the cloud API compare-and-swap. A concurrent cloud edit
    between the read and write remains a limitation and requires resolution.
    """
    if not math.isfinite(float(grams)) or grams<=0: raise ValueError('Invalid grams')
    old=read_weight(spool_id)
    if old != expected_weight: raise ReconciliationRequired('Cloud weight changed before write')
    new=max(0,round(old-grams))
    with db:
        if db.execute('SELECT 1 FROM writes WHERE job_id=?',(str(job_id),)).fetchone():
            raise ReconciliationRequired('An attempt already exists')
        db.execute('INSERT INTO writes(job_id,spool_id,state,old_weight,new_weight,created) VALUES (?,?,?,?,?,?)',
                   (str(job_id),str(spool_id),'uncertain',old,new,o.now()))
    try:
        write_weight(spool_id,new)
        if read_weight(spool_id)!=new: raise ReconciliationRequired('Cloud readback differs')
    except Exception as e:
        raise ReconciliationRequired('Result uncertain; do not retry') from e
    with db:
        db.execute("UPDATE writes SET state='applied' WHERE job_id=?",(str(job_id),))
    return new
