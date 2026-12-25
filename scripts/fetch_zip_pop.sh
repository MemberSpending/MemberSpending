#!/bin/bash
# Block -> ZIP area, block -> district and block population, trimmed to the columns we need. Runs once per district map.
# Usage: fetch_zip_pop.sh  (writes data/raw/census/{block_zcta,pop_XX}.txt and cd119.zip)
set -uo pipefail
cd "$(dirname "$0")/../data/raw/census"; UA="MemberSpending.com data build"
C=https://www2.census.gov
[ -s cd119.zip ] || curl -sfL -A "$UA" -o cd119.zip $C/programs-surveys/decennial/rdo/mapping-files/2025/119-congressional-district-befs/cd119.zip
[ -s cd119_shapes.zip ] || curl -sfL -A "$UA" -o cd119_shapes.zip $C/geo/tiger/GENZ2024/shp/cb_2024_us_cd119_5m.zip || curl -sfL -A "$UA" -o cd119_shapes.zip $C/geo/tiger/GENZ2024/shp/cb_2024_us_cd119_500k.zip
( [ -s block_zcta.txt ] || { curl -sfL --retry 3 -A "$UA" $C/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tabblock20_natl.txt | awk -F'|' 'NR==1{for(i=1;i<=NF;i++){if($i=="GEOID_ZCTA5_20")z=i;if($i=="GEOID_TABBLOCK_20")b=i};next} $z!=""{print $b"|"$z}' > bz.tmp && mv bz.tmp block_zcta.txt; } ) &
one(){ n=$1; s=$2; [ -s pop_$s.txt ] && return; curl -sfL --retry 3 -A "MemberSpending.com data build" -o $s.zip "https://www2.census.gov/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171/$n/${s}2020.pl.zip" && unzip -p $s.zip ${s}geo2020.pl | LC_ALL=C awk -F'|' '$3=="750" && $91>0{print $10"|"$91}' > $s.tmp && mv $s.tmp pop_$s.txt; rm -f $s.zip; }
export -f one
echo "Alabama al Alaska ak Arizona az Arkansas ar California ca Colorado co Connecticut ct Delaware de District_of_Columbia dc Florida fl Georgia ga Hawaii hi Idaho id Illinois il Indiana in Iowa ia Kansas ks Kentucky ky Louisiana la Maine me Maryland md Massachusetts ma Michigan mi Minnesota mn Mississippi ms Missouri mo Montana mt Nebraska ne Nevada nv New_Hampshire nh New_Jersey nj New_Mexico nm New_York ny North_Carolina nc North_Dakota nd Ohio oh Oklahoma ok Oregon or Pennsylvania pa Puerto_Rico pr Rhode_Island ri South_Carolina sc South_Dakota sd Tennessee tn Texas tx Utah ut Vermont vt Virginia va Washington wa West_Virginia wv Wisconsin wi Wyoming wy" | xargs -n2 | xargs -P5 -L1 bash -c 'one "$0" "$1"'
wait; ls pop_*.txt | wc -l; wc -l block_zcta.txt; ls -la cd119*.zip
