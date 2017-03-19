#!/bin/bash
$HOME = /data/project/ytcleaner/
#$ -N cron-tools.ytcleaner-1
#$ -M mbch331.wikipedia@gmail.com
#$ -o /dev/null
#$ -e $HOME/log/cron-tools.ytcleaner-1.err
#$ -b y
#$ -sync y

cd $HOME/log
wget -O - -a $HOME/log/cleaner.log "http://tools.wmflabs.org/ytcleaner/invokecleaner.php" 2>&1 | mail -e -s "YTcleaner cron" mbch331.wikipedia@gmail.com
