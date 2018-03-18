<?php

include_once('errorhandle.php');
setlocale(LC_ALL, 'nl_NL');
date_default_timezone_set('Europe/Amsterdam');
ini_set('default_charset', 'UTF-8');
ini_set('display_errors',1);

function is_cli()
{
    if( defined('STDIN') )
    {
        return true;
    }
     
    if( empty($_SERVER['REMOTE_ADDR']) and !isset($_SERVER['HTTP_USER_AGENT']) and count($_SERVER['argv']) > 0) 
    {
        return true;
    } 
     
    return false;
}
if (is_cli()) { die ('Webmode only'); }
