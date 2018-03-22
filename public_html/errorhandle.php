<?php

function Error_Handle($level, $message, $file, $line) {
    global $header, $err_msg, $php_errormsg, $_SERVER;
    $lvl = array(1 => "fatale run-time fouten", 2 => "run-time waarschuwingen (niet fatale fouten)", 4 => "compile-time parse errors", 8 => "run-time opmerkingen (minder belangrijk dan waarschuwingen)", 16 => "fatale fouten die gebeuren terwijl PHP opstart", 32 => "waarschuwingen (niet fatale fouten) die gegeven worden terwijl PHP opstart", 64 => "fatale compile-time fout", 128 => "compile-time waarschuwingen (niet fatale fouten)", 256 => "door de gebruiker gegenereerde foutmelding", 512 => "door de gebruiker gegenereerde waarschuwing", 1024 => "door de gebruiker gegenereerde opmerking");
    $header .= "From: Error Master <info@remkodekeijzer.nl>";
    $header .= "\r\nX-mailer: PHP/".phpversion();
    $header .= "\r\nContent-type: text/plain; charset=utf-8";
    $header .= "\r\nContent-Transfer-Encoding: 8bit";
    $header .= "\r\nImportance: High";
    $header .= "\r\nX-priority: 1 (High)";
    $err_msg .= "Er is een fout opgetreden: $lvl[$level]\r\n";
    $err_msg .= "Bestand: $file\r\n Regel: $line\r\n";
    $err_msg .= "Foutmelding: $message\r\n";
    if (strstr($message, 'MySQL') != "") {
	$err_msg .= "MySQL-fouten: ".mysql_error()."\r\n";
    }
    $err_msg .= "-------------------------------------------------------------------------------";
    $err_msg .= "\r\nRA: " . $_SERVER['REMOTE_ADDR'] . "\r\nREF: ".isset($_SERVER['HTTP_REFERER']) ? $_SERVER['HTTP_REFERER']:'';
    $err_msg .= "\r\nUA: " . $_SERVER['HTTP_USER_AGENT'] . "\r\nSS: " . $_SERVER['SERVER_SOFTWARE'] . "\r\nHOST " . $_SERVER['HTTP_HOST'] . "\r\n";
    $err_msg .= "-------------------------------------------------------------------------------\r\n";
    error_log($err_msg, 1, 'remko@remkodekeijzer.nl', $header);
    die("<br><span class=\"unnamed1\">Er is een fout op deze pagina opgetreden. De beheerder is al ingelicht.</span>");
}

$old_error_handler = set_error_handler("Error_Handle");

