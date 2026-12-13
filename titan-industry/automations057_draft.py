from datetime import date
from collections import Counter
import math
def archive_folio_missing(v):
    return sorted(set(range(min(v),max(v)+1))-set(v))

def archive_checksum_mismatch(a,b):
    return sorted(k for k in a.keys()&b.keys() if a[k]!=b[k])

def archive_box_fit(w,h,items):
    return [i for i,a,b in items if (a<=w and b<=h) or (b<=w and a<=h)]

def archive_duplicate_page_labels(v):
    return sorted(k for k,n in Counter(v).items() if n>1)

def archive_sequence_inversions(v):
    return sum(a>b for i,a in enumerate(v) for b in v[i+1:])

def archive_scan_resolution(mm,dpi):
    return math.ceil(mm*dpi/25.4)

def archive_storage_projection(sizes,copies,overhead):
    return math.ceil(sum(sizes)*copies*(1+overhead))

def archive_identifier_check_digit(s):
    return str((-sum((3 if i%2==0 else 1)*int(x) for i,x in enumerate(s[::-1])))%10)

def archive_date_precision(s):
    return {4:'year',7:'month',10:'day'}.get(len(s),'unknown')

def archive_range_intersection(a,b):
    return [max(a[0],b[0]),min(a[1],b[1])] if max(a[0],b[0])<=min(a[1],b[1]) else []

def archive_path_depth(paths):
    return {p:len([x for x in p.split('/') if x]) for p in paths}

def archive_extension_inventory(paths):
    return dict(Counter(p.rsplit('.',1)[-1].lower() for p in paths if '.' in p))

def archive_page_spread(n):
    return [[i,i+1] for i in range(1,n,2)]+([[n]] if n%2 else [])

def archive_label_padding(v,width):
    return [str(x).zfill(width) for x in v]

def archive_text_density(text,area):
    return len(''.join(text.split()))/area

def archive_image_uncompressed_bytes(w,h,depth,channels):
    return math.ceil(w*h*depth*channels/8)

SPECS=[["archive_folio_missing",[[1,3]],[2]],["archive_checksum_mismatch",[{"a":"x"},{"a":"y"}],["a"]],["archive_box_fit",[10,20,[["A",15,8],["B",30,8]]],["A"]],["archive_duplicate_page_labels",[["A","B","A"]],["A"]],["archive_sequence_inversions",[[3,1,2]],2],["archive_scan_resolution",[25.4,300],300],["archive_storage_projection",[[100,200],2,0.1],660],["archive_identifier_check_digit",["123"],"6"],["archive_date_precision",["2026-12"],"month"],["archive_range_intersection",[[1,5],[3,7]],[3,5]],["archive_path_depth",[["a/b","a"]],{"a/b":2,"a":1}],["archive_extension_inventory",[["a.JPG","b.jpg"]],{"jpg":2}],["archive_page_spread",[5],[[1,2],[3,4],[5]]],["archive_label_padding",[[1,12],3],["001","012"]],["archive_text_density",["a b",2],1],["archive_image_uncompressed_bytes",[10,10,8,3],300]]
