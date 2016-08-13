<?php

if ($_SERVER['HTTP_USER_AGENT'] == 'Weberknecht' || $_SERVER['HTTP_USER_AGENT'] == 'Wotbox/2.01 (+http://www.wotbox.com/bot/)') {
    header('HTTP/1.1 404 Page not found');
    die();
}

