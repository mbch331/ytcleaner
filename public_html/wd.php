<?php
if(!isset($_GET)||!isset($_SERVER['HTTP_REFERER']))
{
	if($_SERVER['HTTP_USER_AGENT']=='Weberknecht') {header('HTTP/1.1 404 Page not found'); die();}
	header('X-Robots-Tag: noindex');
	die('Illegal access to this script. Only to be used in scripts to redirect to Wikidata');
}
else
{
	header('X-Robots-Tag: noindex');
	header('Location: https://www.wikidata.org/wiki/'.$_GET['wdpage']);
}
?>
