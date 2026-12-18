"""Reproduce the 0016 edge ordering on hosts with different SIMD support.

The order of exact ties in NumPy's default argsort depends on the CPU.
It affects the selected geometry because each endpoint can be used once
in a simplification step. This offline scalar sort fixes a specific order
for ties. The eight-element groups and 256-element network cutoff are
part of the asset recipe. A stable sort alone changes the 0016 assets.
"""
import numpy as np
def legacy_order(values):
    values = np.asarray(values)
    if values.ndim != 1 or not np.isfinite(values).all():
        raise ValueError("expected finite edge costs in a one-dimensional array")
    keys = values.tolist()
    n = len(keys)
    order = list(range(n))
    if n < 2 or all(a <= b for a,b in zip(keys,keys[1:])):
        return np.array(order, dtype=np.intp)
    keys.append(float('inf'))
    def section(lo,hi,depth):
        size = hi-lo
        if size <= 256:
            # Merge ascending runs using mirrored pairs, then parallel pairs.
            span = 1 << (size-1).bit_length()
            ids = order[lo:hi]+[n]*(span-size)
            width = 2
            while width <= span:
                step = width
                while step >= 2:
                    half = step//2
                    for start in range(0,span,step):
                        for i in range(start,start+half):
                            j = start*2 + step-1-i if step==width else i+half
                            if keys[ids[i]] > keys[ids[j]]:
                                ids[i],ids[j] = ids[j],ids[i]
                    step //= 2
                width *= 2
            order[lo:hi] = ids[:size]
            return
        if not depth:
            # Bound recursion on pathological input.
            order[lo:hi] = sorted(order[lo:hi],key=keys.__getitem__)
            return
        pivot = sorted(keys[order[lo+i*((size-1)//8)]] for i in range(1,9))[4]
        # Peel the remainder, then process 32 keys at a time. Save both
        # end blocks to leave room for writes into the same order array.
        p,q=lo,hi
        for _ in range(size%32):
            if keys[order[p]] < pivot:
                p += 1
            else:
                q -= 1
                order[p],order[q] = order[q],order[p]
        left,right=p+32,q-32
        first,last=order[p:left],order[right:q]
        def split(block):
            nonlocal p,q
            for lane in range(0,32,8):
                high=[]
                for k in block[lane:lane+8]:
                    if keys[k]<pivot:
                        order[p]=k
                        p+=1
                    else:high.append(k)
                order[q-len(high):q]=high
                q-=len(high)
        while left!=right:
            if q-right < left-p:
                right-=32
                split(order[right:right+32])
            else:
                split(order[left:left+32])
                left+=32
        split(first)
        split(last)
        if p>lo:section(lo,p,depth-1)
        if p<hi and any(keys[k]>pivot for k in order[p:hi]):section(p,hi,depth-1)
    section(0,n,2*(n.bit_length()-1))
    return np.array(order, dtype=np.intp)
