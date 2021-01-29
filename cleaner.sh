#!/bin/bash
HOME=/data/project/ytcleaner
#$ -N cron-tools.ytcleaner-1
#$ -M mbch331.wikipedia@gmail.com
#$ -o /dev/null
#$ -e $HOME/log/cron-tools.ytcleaner-1.err
#$ -b y
#$ -sync y

cd $HOME/log
wget -O - -a $HOME/log/cleaner.log "https://ytcleaner.toolforge.org/invokecleaner.php" --user-agent="Mbchbot/0.1" >/dev/null 2>&1
find . -type f  \( -iname "cleaner.*" ! -iname "cleaner.log" \) -delete
