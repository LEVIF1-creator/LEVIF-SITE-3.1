from datetime import date
from collections import Counter
import math
def spectral_local_peaks(v):
    return [i for i in range(1,len(v)-1) if v[i]>v[i-1] and v[i]>v[i+1]]

def spectral_centroid(v):
    return sum(i*x for i,x in enumerate(v))/sum(v)

def signal_zero_crossings(v):
    return sum(a*b<0 for a,b in zip(v,v[1:]))

def signal_rms(v):
    return math.sqrt(sum(x*x for x in v)/len(v))

def signal_crest_factor(v):
    return max(map(abs,v))/math.sqrt(sum(x*x for x in v)/len(v))

def optical_diopter(f):
    return 1/f

def optical_thin_lens_image_distance(f,u):
    return 1/(1/f-1/u)

def optical_aperture_area(diameter):
    return math.pi*diameter**2/4

def image_pixel_density(pixels,mm):
    return pixels*25.4/mm

def image_crop_bounds(w,h,x,y,cw,ch):
    return [max(0,x),max(0,y),min(w,x+cw),min(h,y+ch)]

def image_aspect_reduce(w,h):
    return [w//math.gcd(w,h),h//math.gcd(w,h)]

def image_tile_count(w,h,tile):
    return math.ceil(w/tile)*math.ceil(h/tile)

def audio_sample_bytes(seconds,rate,channels,bits):
    return int(seconds*rate*channels*bits/8)

def audio_delay_distance(ms,speed):
    return ms*speed/1000

def audio_mix_headroom(levels):
    return -20*math.log10(sum(10**(x/20) for x in levels))

def audio_frequency_octaves(low,high):
    return math.log2(high/low)

def geometry_polygon_area(p):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1])))/2

def geometry_path_length(p):
    return sum(math.dist(a,b) for a,b in zip(p,p[1:]))

def geometry_bbox(p):
    return [min(x for x,y in p),min(y for x,y in p),max(x for x,y in p),max(y for x,y in p)]

def geometry_circle_chord(r,d):
    return 2*math.sqrt(r*r-d*d)

def geometry_slope_percent(rise,run):
    return 100*rise/run

def geometry_sector_area(r,angle):
    return math.pi*r*r*angle/360

def geometry_annulus_area(outer,inner):
    return math.pi*(outer**2-inner**2)

def geometry_ellipse_area(a,b):
    return math.pi*a*b

def text_ngram_counts(s,n):
    return dict(Counter(s[i:i+n] for i in range(len(s)-n+1)))

def text_line_widths(s):
    return [len(x) for x in s.splitlines()]

def text_prefix_matches(v,p):
    return [x for x in v if x.casefold().startswith(p.casefold())]

def text_word_positions(s,w):
    return [i for i,x in enumerate(s.split()) if x==w]

def text_unique_order(v):
    return list(dict.fromkeys(v))

def text_field_redaction(row,fields):
    return {k:('[redacted]' if k in fields else v) for k,v in row.items()}

def text_token_jaccard(a,b):
    return len(set(a.split())&set(b.split()))/len(set(a.split())|set(b.split()))

def text_column_transpose(rows):
    return [list(x) for x in zip(*rows)]

def calendar_weekday_count(start,end):
    return sum((date.fromisoformat(start).toordinal()+i-1)%7<5 for i in range((date.fromisoformat(end)-date.fromisoformat(start)).days+1))

def calendar_month_bucket(v):
    return dict(Counter(x[:7] for x in v))

def calendar_missing_months(v):
    return [m for m in range(1,13) if m not in {date.fromisoformat(x).month for x in v}]

def calendar_iso_week(s):
    return list(date.fromisoformat(s).isocalendar())

def stats_rank_ties(v):
    return [1+sum(y<x for y in v) for x in v]

def stats_moving_range(v):
    return [abs(b-a) for a,b in zip(v,v[1:])]

def stats_cumulative_share(v):
    return [sum(v[:i+1])/sum(v) for i in range(len(v))]

def stats_median_absolute_deviation(v):
    return sorted(abs(x-sorted(v)[len(v)//2]) for x in v)[len(v)//2]

def stats_sign_balance(v):
    return [sum(x<0 for x in v),sum(x==0 for x in v),sum(x>0 for x in v)]

def stats_weighted_variance(v,w):
    return sum(b*(a-sum(x*y for x,y in zip(v,w))/sum(w))**2 for a,b in zip(v,w))/sum(w)

def stats_pairwise_distance(v):
    return [abs(a-b) for i,a in enumerate(v) for b in v[i+1:]]

def stats_run_lengths(v):
    return [j-i for i,j in zip([0]+[k for k in range(1,len(v)) if v[k]!=v[k-1]],[k for k in range(1,len(v)) if v[k]!=v[k-1]]+[len(v)])]

def grid_neighbor_sum(g,r,c):
    return sum(g[i][j] for i,j in [(r-1,c),(r+1,c),(r,c-1),(r,c+1)] if 0<=i<len(g) and 0<=j<len(g[i]))

def grid_rotate_clockwise(g):
    return [list(x) for x in zip(*g[::-1])]

def grid_diagonal_sum(g):
    return sum(row[i] for i,row in enumerate(g))

def grid_sparse_coordinates(g):
    return [[i,j,x] for i,row in enumerate(g) for j,x in enumerate(row) if x]

SPECS=[["spectral_local_peaks",[[1,8,2]],[1]],["spectral_centroid",[[0,2,2]],1.5],["signal_zero_crossings",[[-1,2,-3]],2],["signal_rms",[[3,3]],3],["signal_crest_factor",[[2,2]],1],["optical_diopter",[0.5],2],["optical_thin_lens_image_distance",[2,4],4],["optical_aperture_area",[2],3.141592653589793],["image_pixel_density",[100,25.4],100],["image_crop_bounds",[100,100,-5,10,20,30],[0,10,15,40]],["image_aspect_reduce",[1920,1080],[16,9]],["image_tile_count",[100,200,64],8],["audio_sample_bytes",[2,100,2,16],800],["audio_delay_distance",[1000,343],343],["audio_mix_headroom",[[0]],0],["audio_frequency_octaves",[100,400],2],["geometry_polygon_area",[[[0,0],[2,0],[0,2]]],2],["geometry_path_length",[[[0,0],[3,4]]],5],["geometry_bbox",[[[1,2],[3,4]]],[1,2,3,4]],["geometry_circle_chord",[5,3],8],["geometry_slope_percent",[1,4],25],["geometry_sector_area",[2,90],3.141592653589793],["geometry_annulus_area",[2,1],9.42477796076938],["geometry_ellipse_area",[2,3],18.84955592153876],["text_ngram_counts",["aba",2],{"ab":1,"ba":1}],["text_line_widths",["a\nabc"],[1,3]],["text_prefix_matches",[["Ab","cd"],"a"],["Ab"]],["text_word_positions",["a b a","a"],[0,2]],["text_unique_order",[[2,1,2]],[2,1]],["text_field_redaction",[{"a":1,"b":2},["a"]],{"a":"[redacted]","b":2}],["text_token_jaccard",["a b","b"],0.5],["text_column_transpose",[[[1,2],[3,4]]],[[1,3],[2,4]]],["calendar_weekday_count",["2026-12-14","2026-12-18"],5],["calendar_month_bucket",[["2026-01-01","2026-01-02"]],{"2026-01":2}],["calendar_missing_months",[["2026-01-01"]],[2,3,4,5,6,7,8,9,10,11,12]],["calendar_iso_week",["2026-12-14"],[2026,51,1]],["stats_rank_ties",[[3,1,3]],[2,1,2]],["stats_moving_range",[[1,4,2]],[3,2]],["stats_cumulative_share",[[1,1]],[0.5,1]],["stats_median_absolute_deviation",[[1,2,3,4]],1],["stats_sign_balance",[[-1,0,2]],[1,1,1]],["stats_weighted_variance",[[1,3],[1,1]],1],["stats_pairwise_distance",[[1,3,4]],[2,3,1]],["stats_run_lengths",[[1,1,2]],[2,1]],["grid_neighbor_sum",[[[1,2],[3,4]],0,0],5],["grid_rotate_clockwise",[[[1,2],[3,4]]],[[3,1],[4,2]]],["grid_diagonal_sum",[[[1,2],[3,4]]],5],["grid_sparse_coordinates",[[[0,2],[0,0]]],[[0,1,2]]]]
