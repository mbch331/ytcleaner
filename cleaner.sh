#!/bin/bash
#$ -N cron-tools.ytcleaner-1
#$ -M mbch331.wikipedia@gmail.com
#$ -o -
#$ -e -

 wget -O - http://tools.wmflabs.org/ytcleaner/invokecleaner.php 2>&1 | mail -e -s "YTCleaner cron"  mbch331.wikipedia@gmail.com
