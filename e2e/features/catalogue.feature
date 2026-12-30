Feature: Catalogue

  Scenario: A visitor sees the albums of the catalogue
    When a visitor who is not logged in opens the catalogue
    Then the page heading is "Catalogue"
    And the album "1989" by "Taylor Swift" is on the first page of the catalogue
