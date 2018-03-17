<?php

if ($_SERVER['HTTP_USER_AGENT'] !== 'Mbchbot/0.1')  {
    header('HTTP/1.1 403 Forbidden');
    die();
}

