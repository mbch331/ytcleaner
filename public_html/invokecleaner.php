<?php

use Remko\DataHandler;
use Remko\Log;

require_once(__DIR__ . '/header.inc');
require_once(__DIR__ . '/disallow.php');
require_once(__DIR__ . "/../vendor/autoload.php");
header('Content-Type: text/html; charset=UTF-8');

$log = new Log();
$datahandler = new DataHandler();

$result = $datahandler->processSparqlFile('includes/ytquery.sparql');

if (is_string($result)) {
    $log->logResult($result);
}
