<?php

/*
 * Copyright (C) 2020 Remko
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

namespace Remko;

use function defined;

/**
 * Description of Global
 *
 * @author Remko
 */
class GlobalFuncs
{

    /**
     *
     * @return boolean
     */
    public function isCli()
    {
        if (defined('STDIN')) {
            return true;
        }

        if (
            empty($_SERVER['REMOTE_ADDR'])
            && !isset($_SERVER['HTTP_USER_AGENT'])
            && isset($_SERVER['argv'])
            && is_array($_SERVER['argv'])
            && count($_SERVER['argv']) > 0
        ) {
            return true;
        }

        return false;
    }
}
