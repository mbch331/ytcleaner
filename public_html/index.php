<?php
require_once('header.inc');
?>
<!doctype HTML>
<html>
    <head>
	<meta charset="UTF-8">
	<title>YouTube Channel ID cleaner for Wikidata</title>
	<meta name="description" content="Simple PHP script that uses Wikidata SPARQL to find incorrect values for Wikidata property P2397 and checkes the Google YouTube API to check for the correct values and accordingly updates Wikidata using the Wikidata API">
    </head>
    <body>
	<h1>YouTube Channel ID cleaner for Wikidata</h1>
	<p>This tool checks Wikidata SPARQL for items with incorrect values for <a href="wd.php?wdpage=Property:P2397" rel="Property definition" target="_blank">P2397</a>, then checks the Google YouTube API for the correct values and if found updates them accordingly and if not found sets the value to "novalue".</p>
	<ul>
	    <li><a href="invokecleaner.php" rel="nofollow">The tool itself</a></li>
	    <li><a href="https://gitlab.com/mbch331/YTCleaner/tree/master" rel="source code" target="_blank">The source code</a></li>
	    <li><a href="logfile.php" rel="nofollow">Logfile</a></li>
	</ul>
	<small>Source code available under <a href="http://www.gnu.org/licenses/gpl-3.0.txt" target="_blank">GNU GPL 3</a></small>
    </body>
</html>
