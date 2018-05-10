#!/bin/bash
HOME=/data/project/ytcleaner
#$ -N cron-tools.ytcleaner-1
#$ -M mbch331.wikipedia@gmail.com
#$ -o /dev/null
#$ -e $HOME/log/cron-tools.ytcleaner-1.err
#$ -b y
#$ -sync y

cd $HOME/log
content=$(wget -O - -a $HOME/log/cleaner.log "http://tools.wmflabs.org/ytcleaner/invokecleaner.php" --user-agent="Mbchbot/0.1" 2>&1)
echo -e "Subject: YTcleaner cron\nContent-Type: text/html;charset=utf-8\nMIME-Version: 1.0\n\n$content" | /usr/sbin/exim -odf -i mbch331.wikipedia@gmail.com
