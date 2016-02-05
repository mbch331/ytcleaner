<?php
require_once('header.inc');
?>
<!doctype HTML>
<html>
<head>
<meta charset="UTF-8">
<meta name="robots" content="noindex,nofollow">
<title>YouTube Channel ID cleaner for Wikidata - The logfile</title>
<meta name="description" content="Simple PHP script that uses Wikidata SPARQL to find incorrect values for Wikidata property P2397 and checkes the Google YouTube API to check for the correct values and accordingly updates Wikidata using the Wikidata API. The logfile from those actions.">
</head>
<body>
<h1>YouTube Channel ID cleaner for Wikidata - The logfile</h1>
<?php
$logfile='ytcleaner.tsv';
if (file_exists($logfile))
{
	try
	{
		$file=fopen($logfile,'rb');
		while(!feof($file))
		{
			$logcontents[]=fgetcsv($file,$delimiter="\t");
		}
		array_pop($logcontents);
		var_dump($logcontents);
	}
	catch (Exception $e)
	{
		trigger_error('Probleem met logfile: '.$e->getMessage());
	}
}
else
{
	echo("<p>Er is geen logfile aangetroffen.</p>\r\n<p>Keer <a href=\"index.php\">terug</a> naar de hoofdpagina.</p>");
}
?>
</body>
</html>
